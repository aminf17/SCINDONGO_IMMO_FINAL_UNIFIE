from django.shortcuts import render, get_object_or_404, redirect
from django.utils import timezone
from django.urls import reverse_lazy
from django.views.generic import CreateView, ListView, UpdateView, DeleteView, FormView, View
from django.contrib.auth.views import LoginView, LogoutView, PasswordChangeView
from django.contrib.auth import authenticate, login, get_user_model
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.utils.decorators import method_decorator
from django_ratelimit.decorators import ratelimit
from django import forms

from .models import User
from .email_service import (
    is_verification_token_valid, send_welcome_email, 
    send_verification_email, generate_verification_token
)
from .password_reset_service import (
    create_reset_token, send_reset_email, get_valid_token,
    send_password_changed_notification, invalidate_all_user_sessions
)
from .forms import (
    LoginForm, RegisterForm, UserManagementForm, UserCreationFormWithPassword,
    ClientProfileForm, ClientChangePasswordForm
)
from .mixins import RoleRequiredMixin
from sales.utils import get_pending_unite_and_clear
from core.utils import audit_log

User = get_user_model()

# Page d'attente après inscription
def registration_pending(request):
    return render(request, 'accounts/registration_pending.html')

# Vue de vérification d'email
def verify_email(request, token):
    user = get_object_or_404(User, email_verification_token=token)
    if is_verification_token_valid(user, token):
        user.email_verified = True
        user.is_active = True
        user.email_verification_token = None
        user.save(update_fields=["email_verified", "is_active", "email_verification_token"])
        
        # Créer l'audit log
        audit_log(
            actor=user,
            obj=user,
            action="email_verified",
            categorie="security",
            resultat="success",
            payload={"email": user.email},
            request=request
        )
        
        # Envoyer l'email de bienvenue
        send_welcome_email(user)
        
        return render(request, 'accounts/email_verified.html', {"user": user})
    
    return render(request, 'accounts/email_verification_failed.html', {"user": user})

@method_decorator(ratelimit(key='ip', rate='5/15m', method='POST', block=True), name='dispatch')
class UserLoginView(LoginView):
    template_name = 'accounts/login.html'
    authentication_form = LoginForm

    def form_valid(self, form):
        """
        Vérifie que l'email est vérifié avant de permettre la connexion
        """
        user = form.get_user()
        
        # Vérifier si l'email est vérifié
        if not user.email_verified:
            messages.error(
                self.request,
                "Veuillez vérifier votre adresse email avant de vous connecter. "
                "Consultez votre boîte mail pour le lien de vérification."
            )
            return redirect('registration_pending')
        
        # Continuer avec la connexion normale
        return super().form_valid(form)

    def get_success_url(self):
        """
        Redirection intelligente après login :
        1. Si un client venait pour réserver un lot → reprendre la réservation
        2. Sinon, rediriger selon le rôle :
           - CLIENT → dashboard client
           - COMMERCIAL → dashboard commercial
           - ADMIN → dashboard admin
        3. Sinon → accueil
        """
        request = self.request
        user = request.user
        
        # 1) Vérifier si une réservation était en attente
        unite_id = get_pending_unite_and_clear(request)
        if unite_id:
            return reverse_lazy('start_reservation', kwargs={'unite_id': unite_id})
        
        # 2) Redirection par rôle
        if user.is_client:
            return reverse_lazy('client_dashboard')
        elif user.is_commercial:
            return reverse_lazy('commercial_dashboard')
        elif user.is_admin_scindongo:
            return reverse_lazy('admin_dashboard')
        
        # 3) Sinon accueil
        return self.get_redirect_url() or reverse_lazy('home')


class UserLogoutView(LogoutView):
    next_page = reverse_lazy('home')



@method_decorator(ratelimit(key='ip', rate='3/15m', method='POST', block=True), name='dispatch')
class RegisterView(CreateView):
    template_name = 'accounts/register.html'
    form_class = RegisterForm

    def form_valid(self, form):
        """
        Crée l'utilisateur INACTIF et envoie l'email de vérification
        """
        try:
            # Créer l'utilisateur inactif
            user = form.save(commit=False)
            user.is_active = False  # Compte inactif jusqu'à vérification
            user.email_verified = False
            
            # Générer le token de vérification
            user.email_verification_token = generate_verification_token()
            user.email_verification_sent_at = timezone.now()
            user.save()
            
            # Créer l'audit log
            audit_log(
                actor=user,
                obj=user,
                action="user_registered",
                categorie="security",
                resultat="success",
                payload={
                    "email": user.email,
                    "first_name": user.first_name,
                    "last_name": user.last_name,
                },
                request=self.request
            )
            
            # Envoyer l'email de vérification
            email_result = send_verification_email(user, self.request)
            
            if not email_result['success']:
                # Si l'envoi échoue, supprimer l'utilisateur
                user.delete()
                
                # Audit log de l'échec
                audit_log(
                    actor=None,
                    obj=user,
                    action="email_verification_failed",
                    categorie="security",
                    resultat="failure",
                    payload={
                        "email": user.email,
                        "error_code": email_result.get('error_code'),
                        "error_message": email_result.get('error_message')
                    },
                    request=self.request
                )
                
                # Afficher un message d'erreur spécifique
                error_message = email_result.get('error_message', 
                    "Impossible d'envoyer l'email de vérification. Veuillez réessayer."
                )
                messages.error(self.request, f"❌ {error_message}")
                return self.form_invalid(form)
            
            # Rediriger vers la page d'attente
            return redirect('registration_pending')
            
        except Exception as e:
            # En cas d'erreur, supprimer l'utilisateur si créé
            if hasattr(self, 'user') and self.user.pk:
                self.user.delete()
            messages.error(
                self.request,
                f"Une erreur s'est produite lors de l'inscription: {str(e)}"
            )
            return self.form_invalid(form)

    def get_success_url(self):
        # ne sera normalement pas utilisée car on fait déjà les redirects dans form_valid
        return reverse_lazy('registration_pending')


@method_decorator(ratelimit(key='ip', rate='3/h', method='POST'), name='dispatch')
class ResendVerificationEmailView(View):
    """Vue pour renvoyer l'email de vérification avec limitation de tentatives"""
    
    def post(self, request):
        email = request.POST.get('email')
        
        if not email:
            messages.error(request, "Adresse email manquante.")
            return redirect('login')
        
        try:
            user = User.objects.get(email=email)
            
            # Vérifier si l'utilisateur est déjà vérifié
            if user.email_verified:
                messages.info(request, "Votre email est déjà vérifié. Vous pouvez vous connecter.")
                return redirect('login')
            
            # Vérifier si un email a été envoyé récemment (moins de 2 minutes)
            if user.email_verification_sent_at:
                from django.utils import timezone
                time_since_last = timezone.now() - user.email_verification_sent_at
                if time_since_last.total_seconds() < 120:
                    wait_time = 120 - int(time_since_last.total_seconds())
                    messages.warning(
                        request,
                        f"Un email a déjà été envoyé récemment. "
                        f"Veuillez patienter encore {wait_time} secondes avant de réessayer."
                    )
                    return redirect('registration_pending')
            
            # Renvoyer l'email
            email_result = send_verification_email(user, request)
            
            if email_result['success']:
                messages.success(
                    request,
                    "✅ Un nouvel email de vérification a été envoyé. Vérifiez votre boîte de réception."
                )
                # Audit log
                audit_log(
                    actor=None,
                    obj=user,
                    action="verification_email_resent",
                    categorie="security",
                    resultat="success",
                    payload={"email": email},
                    request=request
                )
            else:
                # Afficher un message d'erreur spécifique
                error_message = email_result.get('error_message', 
                    "Erreur lors de l'envoi de l'email. Veuillez réessayer plus tard."
                )
                messages.error(request, f"❌ {error_message}")
                
                # Audit log
                audit_log(
                    actor=None,
                    obj=user,
                    action="verification_email_resend_failed",
                    categorie="security",
                    resultat="failure",
                    payload={
                        "email": email,
                        "error_code": email_result.get('error_code'),
                        "error_message": email_result.get('error_message')
                    },
                    request=request
                )
            
        except User.DoesNotExist:
            # Ne pas révéler si l'email existe ou non (sécurité)
            messages.info(
                request,
                "Si cette adresse email existe, un email de vérification a été envoyé."
            )
        
        return redirect('registration_pending')


# === Gestion des utilisateurs (ADMIN uniquement) ===

class UserListView(RoleRequiredMixin, ListView):
    """Liste des utilisateurs (ADMIN uniquement)"""
    model = User
    template_name = 'accounts/user_list.html'
    context_object_name = 'users'
    required_roles = ["ADMIN"]
    paginate_by = 20

    def get_queryset(self):
        return User.objects.all().prefetch_related('roles').order_by('-date_joined')


class UserCreateView(RoleRequiredMixin, CreateView):
    """Créer un nouvel utilisateur (ADMIN uniquement)"""
    model = User
    form_class = UserCreationFormWithPassword
    template_name = 'accounts/user_form.html'
    required_roles = ["ADMIN"]
    success_url = reverse_lazy('user_list')

    def form_valid(self, form):
        messages.success(self.request, f"Utilisateur {form.cleaned_data['username']} créé avec succès.")
        return super().form_valid(form)


class UserUpdateView(RoleRequiredMixin, UpdateView):
    """Modifier un utilisateur (ADMIN uniquement)"""
    model = User
    form_class = UserManagementForm
    template_name = 'accounts/user_form.html'
    required_roles = ["ADMIN"]
    success_url = reverse_lazy('user_list')

    def form_valid(self, form):
        messages.success(self.request, f"Utilisateur {form.cleaned_data['username']} modifié avec succès.")
        return super().form_valid(form)


class UserDeleteView(RoleRequiredMixin, DeleteView):
    """Supprimer un utilisateur (ADMIN uniquement)"""
    model = User
    required_roles = ["ADMIN"]
    success_url = reverse_lazy('user_list')

    def post(self, request, *args, **kwargs):
        """Suppression directe sans page de confirmation"""
        messages.success(request, "Utilisateur supprimé avec succès.")
        return self.delete(request, *args, **kwargs)


# === Gestion du profil client ===

class ClientProfileUpdateView(LoginRequiredMixin, UpdateView):
    """Modifier le profil du client (prénom, nom, email)"""
    model = User
    form_class = ClientProfileForm
    template_name = 'accounts/edit_profile.html'
    success_url = reverse_lazy('client_dashboard')
    
    def get_object(self, queryset=None):
        """Retourner l'utilisateur connecté"""
        return self.request.user
    
    def form_valid(self, form):
        messages.success(self.request, "✅ Votre profil a été mis à jour avec succès.")
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = "Modifier mon profil"
        return context


class ClientChangePasswordView(LoginRequiredMixin, PasswordChangeView):
    """Changer le mot de passe du client"""
    form_class = ClientChangePasswordForm
    template_name = 'accounts/change_password.html'
    success_url = reverse_lazy('client_dashboard')
    
    def form_valid(self, form):
        messages.success(self.request, "✅ Votre mot de passe a été changé avec succès.")
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = "Changer mon mot de passe"
        return context


# === Gestion du profil pour COMMERCIAL ===

class CommercialProfileUpdateView(RoleRequiredMixin, LoginRequiredMixin, UpdateView):
    """Permet au commercial de modifier son profil personnel"""
    required_roles = ["COMMERCIAL"]
    model = User
    form_class = ClientProfileForm
    template_name = 'accounts/edit_profile_commercial.html'
    success_url = reverse_lazy('commercial_dashboard')

    def get_object(self, queryset=None):
        return self.request.user

    def form_valid(self, form):
        messages.success(self.request, "✅ Votre profil a été mis à jour avec succès.")
        return super().form_valid(form)


class CommercialChangePasswordView(RoleRequiredMixin, LoginRequiredMixin, PasswordChangeView):
    """Permet au commercial de changer son mot de passe"""
    required_roles = ["COMMERCIAL"]
    form_class = ClientChangePasswordForm
    template_name = 'accounts/change_password_commercial.html'
    success_url = reverse_lazy('commercial_dashboard')

    def form_valid(self, form):
        messages.success(self.request, "✅ Votre mot de passe a été changé avec succès.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['title'] = "Changer mon mot de passe"
        return context


# === Password Reset ===

class PasswordResetRequestForm(forms.Form):
    """Formulaire de demande de réinitialisation de mot de passe"""
    email = forms.EmailField(
        label="Adresse email",
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'votre.email@exemple.com'
        })
    )


@method_decorator(ratelimit(key='ip', rate='3/15m', method='POST', block=True), name='dispatch')
class PasswordResetRequestView(FormView):
    """Vue pour demander une réinitialisation de mot de passe"""
    template_name = 'accounts/password_reset_request.html'
    form_class = PasswordResetRequestForm
    success_url = reverse_lazy('reset_password_done')
    
    def form_valid(self, form):
        email = form.cleaned_data['email']
        
        try:
            user = User.objects.get(email=email)
            
            # Créer le token de réinitialisation
            token = create_reset_token(user, self.request)
            
            # Envoyer l'email
            success = send_reset_email(user, token, self.request)
            
            # Audit log
            audit_log(
                actor=user,
                obj=user,
                action="password_reset_requested",
                categorie="security",
                resultat="success" if success else "failure",
                payload={
                    "email": email,
                    "success": success
                },
                request=self.request
            )
            
            if not success:
                messages.error(
                    self.request,
                    "Impossible d'envoyer l'email de réinitialisation. Veuillez réessayer plus tard."
                )
                return self.form_invalid(form)
            
        except User.DoesNotExist:
            # Ne pas révéler que l'email n'existe pas (sécurité)
            # On redirige quand même vers la page de succès
            pass
        
        return super().form_valid(form)


def reset_password_done(request):
    """Page de confirmation après demande de réinitialisation"""
    return render(request, 'accounts/password_reset_done.html')


class PasswordResetConfirmForm(forms.Form):
    """Formulaire de confirmation de nouveau mot de passe"""
    password1 = forms.CharField(
        label="Nouveau mot de passe",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Nouveau mot de passe'
        })
    )
    password2 = forms.CharField(
        label="Confirmation du mot de passe",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirmez le mot de passe'
        })
    )
    
    def clean(self):
        cleaned_data = super().clean()
        password1 = cleaned_data.get('password1')
        password2 = cleaned_data.get('password2')
        
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Les deux mots de passe ne correspondent pas.")
        
        # Validation Django du mot de passe
        if password1:
            from django.contrib.auth.password_validation import validate_password
            validate_password(password1)
        
        return cleaned_data


class PasswordResetConfirmView(FormView):
    """Vue pour confirmer la réinitialisation avec un nouveau mot de passe"""
    template_name = 'accounts/password_reset_confirm.html'
    form_class = PasswordResetConfirmForm
    success_url = reverse_lazy('login')
    
    def dispatch(self, request, *args, **kwargs):
        # Vérifier la validité du token
        self.token = get_valid_token(kwargs.get('token'))
        
        if not self.token:
            messages.error(
                request,
                "Ce lien de réinitialisation est invalide ou a expiré. "
                "Veuillez faire une nouvelle demande."
            )
            return redirect('reset_password_request')
        
        return super().dispatch(request, *args, **kwargs)
    
    def form_valid(self, form):
        user = self.token.user
        new_password = form.cleaned_data['password1']
        
        # Changer le mot de passe
        user.set_password(new_password)
        user.save()
        
        # Marquer le token comme utilisé
        self.token.mark_as_used()
        
        # Invalider toutes les sessions
        invalidate_all_user_sessions(user)
        
        # Envoyer l'email de notification
        send_password_changed_notification(user)
        
        # Audit log
        audit_log(
            actor=user,
            obj=user,
            action="password_reset_completed",
            categorie="security",
            resultat="success",
            payload={"email": user.email},
            request=self.request
        )
        
        messages.success(
            self.request,
            "✅ Votre mot de passe a été réinitialisé avec succès. "
            "Vous pouvez maintenant vous connecter avec votre nouveau mot de passe."
        )
        
        return super().form_valid(form)
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['token'] = self.kwargs.get('token')
        return context
