from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm, PasswordChangeForm
from .models import User, Role
from .email_validator import (
    validate_email_domain, get_error_message, is_allowed_domain, 
    is_disposable_domain, check_email_syntax_strict
)


class LoginForm(AuthenticationForm):
    username = forms.EmailField(label="Email")


class RegisterForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "telephone", "password1", "password2")
        widgets = {
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'Email'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Prénom'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nom'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+221 XX XXX XXXX', 'type': 'tel'}),
        }

    def clean_email(self):
        """
        Valide l'email avec plusieurs vérifications:
        1. Vérification de la syntaxe stricte (bloquer test@, admin@, etc.)
        2. Vérification de l'unicité
        3. Blocage des domaines jetables
        4. Vérification du domaine autorisé
        5. Validation DNS du domaine
        """
        email = self.cleaned_data.get('email')
        
        if not email:
            raise forms.ValidationError("L'adresse email est requise.")
        
        # Normaliser l'email en minuscules
        email = email.lower().strip()
        
        # 1. Vérification syntaxe stricte (bloquer test@, admin@, emails trop courts, etc.)
        is_valid_syntax, error_code = check_email_syntax_strict(email)
        if not is_valid_syntax:
            raise forms.ValidationError(get_error_message(error_code))
        
        # 2. Vérifier l'unicité de l'email
        if User.objects.filter(email=email).exists():
            raise forms.ValidationError(
                "Cette adresse email est déjà utilisée. Veuillez vous connecter ou utiliser une autre adresse."
            )
        
        # 3. Vérifier que le domaine n'est pas jetable
        if is_disposable_domain(email):
            raise forms.ValidationError(
                "Les adresses email temporaires ne sont pas autorisées. Veuillez utiliser une adresse email permanente."
            )
        
        # 4. Vérifier que le domaine est dans la liste autorisée
        if not is_allowed_domain(email):
            domain = email.split('@')[1] if '@' in email else ''
            raise forms.ValidationError(
                f"Le domaine '{domain}' n'est pas autorisé. "
                f"Veuillez utiliser une adresse email professionnelle (Gmail, Hotmail, Yahoo, etc.)."
            )
        
        # 5. Validation DNS du domaine
        is_valid, error_code = validate_email_domain(email)
        if not is_valid:
            raise forms.ValidationError(get_error_message(error_code))
        
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        # On met le username interne = email pour compatibilité éventuelle
        user.username = self.cleaned_data["email"]
        if commit:
            user.save()
        return user


class UserManagementForm(forms.ModelForm):
    """Formulaire pour créer/modifier un utilisateur"""
    roles = forms.ModelMultipleChoiceField(
        queryset=Role.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        label="Rôles"
    )
    
    class Meta:
        model = User
        fields = ['username', 'email', 'first_name', 'last_name', 'telephone', 'is_active', 'is_staff', 'roles']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'telephone': forms.TextInput(attrs={'class': 'form-control', 'type': 'tel'}),
        }


class UserCreationFormWithPassword(UserManagementForm):
    """Formulaire pour créer un utilisateur avec mot de passe"""
    password1 = forms.CharField(
        label="Mot de passe",
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        required=True
    )
    password2 = forms.CharField(
        label="Confirmation mot de passe",
        widget=forms.PasswordInput(attrs={'class': 'form-control'}),
        required=True
    )
    
    class Meta(UserManagementForm.Meta):
        fields = ['username', 'email', 'first_name', 'last_name', 'password1', 'password2', 'is_active', 'is_staff', 'roles']
    
    def clean_password2(self):
        password1 = self.cleaned_data.get('password1')
        password2 = self.cleaned_data.get('password2')
        if password1 and password2 and password1 != password2:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        return password2
    
    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
            self.save_m2m()
        return user


class ClientProfileForm(forms.ModelForm):
    """Formulaire pour modifier le profil du client"""
    
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'telephone']
        widgets = {
            'first_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Prénom'
            }),
            'last_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nom'
            }),
            'telephone': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': '+221 XX XXX XXXX',
                'type': 'tel'
            }),
        }
        labels = {
            'first_name': 'Prénom',
            'last_name': 'Nom',
            'telephone': 'Téléphone',
        }


class ClientChangePasswordForm(PasswordChangeForm):
    """Formulaire pour changer le mot de passe du client"""
    
    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        # Styling Bootstrap
        self.fields['old_password'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Ancien mot de passe'})
        self.fields['new_password1'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Nouveau mot de passe'})
        self.fields['new_password2'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Confirmation du mot de passe'})
    
    old_password = forms.CharField(
        label="Ancien mot de passe",
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    new_password1 = forms.CharField(
        label="Nouveau mot de passe",
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
    new_password2 = forms.CharField(
        label="Confirmation du nouveau mot de passe",
        widget=forms.PasswordInput(attrs={'class': 'form-control'})
    )
