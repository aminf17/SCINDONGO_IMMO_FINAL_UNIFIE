"""
Service pour la gestion de la réinitialisation de mot de passe
"""
import secrets
from datetime import timedelta
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from .models import PasswordResetToken

User = get_user_model()


def generate_reset_token():
    """
    Génère un token sécurisé de 32 bytes (256 bits)
    
    Returns:
        str: Token URL-safe de 43 caractères
    """
    return secrets.token_urlsafe(32)


def create_reset_token(user, request):
    """
    Crée un nouveau token de réinitialisation pour un utilisateur
    
    Args:
        user: Instance du modèle User
        request: Objet HttpRequest pour capturer IP et User-Agent
    
    Returns:
        PasswordResetToken: Le token créé
    """
    # Invalider tous les tokens précédents non utilisés
    PasswordResetToken.objects.filter(
        user=user,
        is_used=False
    ).update(is_used=True)
    
    # Créer le nouveau token
    token = PasswordResetToken.objects.create(
        user=user,
        token=generate_reset_token(),
        expires_at=timezone.now() + timedelta(hours=1),  # Expiration 1 heure
        ip_address=request.META.get('REMOTE_ADDR'),
        # user_agent field temporarily disabled - DB schema doesn't match model yet
        # user_agent=request.META.get('HTTP_USER_AGENT', '')[:500],
    )
    
    return token


def send_reset_email(user, token, request):
    """
    Envoie l'email de réinitialisation de mot de passe
    
    Args:
        user: Instance du modèle User
        token: Instance du modèle PasswordResetToken
        request: Objet HttpRequest pour construire l'URL absolue
    
    Returns:
        bool: True si l'email a été envoyé avec succès
    """
    try:
        # Construire l'URL de réinitialisation
        reset_url = request.build_absolute_uri(
            reverse('reset_password_confirm', args=[token.token])
        )
        
        # Sujet de l'email
        subject = "Réinitialisation de votre mot de passe - SCINDONGO Immo"
        
        # Message en texte brut (fallback)
        message = f"""
Bonjour {user.first_name or user.email},

Vous avez demandé la réinitialisation de votre mot de passe sur SCINDONGO Immo.

Cliquez sur le lien suivant pour créer un nouveau mot de passe :
{reset_url}

⚠️ Ce lien expire dans 1 heure.

Si vous n'avez pas demandé cette réinitialisation, ignorez ce message.

Cordialement,
L'équipe SCINDONGO Immo
        """
        
        # Message HTML (si disponible)
        html_message = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
        .button {{ display: inline-block; background: #667eea; color: white; padding: 15px 30px; text-decoration: none; border-radius: 5px; margin: 20px 0; }}
        .footer {{ text-align: center; margin-top: 20px; font-size: 12px; color: #666; }}
        .warning {{ background: #fff3cd; border-left: 4px solid #ffc107; padding: 15px; margin: 20px 0; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔐 Réinitialisation de mot de passe</h1>
        </div>
        <div class="content">
            <p>Bonjour <strong>{user.first_name or user.email}</strong>,</p>
            
            <p>Vous avez demandé la réinitialisation de votre mot de passe sur <strong>SCINDONGO Immo</strong>.</p>
            
            <p style="text-align: center;">
                <a href="{reset_url}" class="button">Créer un nouveau mot de passe</a>
            </p>
            
            <p style="font-size: 14px; color: #666;">
                Ou copiez ce lien dans votre navigateur :<br>
                <a href="{reset_url}">{reset_url}</a>
            </p>
            
            <div class="warning">
                <strong>⚠️ Important :</strong>
                <ul style="margin: 10px 0;">
                    <li>Ce lien expire dans <strong>1 heure</strong></li>
                    <li>Il ne peut être utilisé qu'<strong>une seule fois</strong></li>
                    <li>Après changement, vous serez déconnecté de toutes vos sessions</li>
                </ul>
            </div>
            
            <p style="margin-top: 30px; font-size: 14px; color: #666;">
                Si vous n'avez pas demandé cette réinitialisation, ignorez ce message. 
                Votre compte reste sécurisé.
            </p>
        </div>
        <div class="footer">
            <p>© 2024 SCINDONGO Immo - Tous droits réservés</p>
        </div>
    </div>
</body>
</html>
        """
        
        # Envoyer l'email
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )
        
        return True
        
    except Exception as e:
        print(f"Erreur lors de l'envoi de l'email de réinitialisation: {e}")
        return False


def send_password_changed_notification(user):
    """
    Envoie une notification par email après changement de mot de passe
    
    Args:
        user: Instance du modèle User
    
    Returns:
        bool: True si l'email a été envoyé avec succès
    """
    try:
        subject = "Votre mot de passe a été modifié - SCINDONGO Immo"
        
        message = f"""
Bonjour {user.first_name or user.email},

Votre mot de passe SCINDONGO Immo a été modifié avec succès.

Si vous n'êtes pas à l'origine de ce changement, contactez-nous immédiatement.

Cordialement,
L'équipe SCINDONGO Immo
        """
        
        html_message = f"""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <style>
        body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; }}
        .container {{ max-width: 600px; margin: 0 auto; padding: 20px; }}
        .header {{ background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 30px; text-align: center; border-radius: 10px 10px 0 0; }}
        .content {{ background: #f9f9f9; padding: 30px; border-radius: 0 0 10px 10px; }}
        .success {{ background: #d4edda; border-left: 4px solid #28a745; padding: 15px; margin: 20px 0; }}
        .footer {{ text-align: center; margin-top: 20px; font-size: 12px; color: #666; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>✅ Mot de passe modifié</h1>
        </div>
        <div class="content">
            <p>Bonjour <strong>{user.first_name or user.email}</strong>,</p>
            
            <div class="success">
                <p><strong>✓</strong> Votre mot de passe SCINDONGO Immo a été modifié avec succès.</p>
            </div>
            
            <p>Pour votre sécurité :</p>
            <ul>
                <li>Vous avez été déconnecté de toutes vos sessions actives</li>
                <li>Utilisez votre nouveau mot de passe pour vous reconnecter</li>
            </ul>
            
            <p style="margin-top: 30px; font-size: 14px; color: #666;">
                <strong>⚠️ Si vous n'êtes pas à l'origine de ce changement</strong>, 
                contactez-nous immédiatement pour sécuriser votre compte.
            </p>
        </div>
        <div class="footer">
            <p>© 2024 SCINDONGO Immo - Tous droits réservés</p>
        </div>
    </div>
</body>
</html>
        """
        
        send_mail(
            subject=subject,
            message=message,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            html_message=html_message,
            fail_silently=False,
        )
        
        return True
        
    except Exception as e:
        print(f"Erreur lors de l'envoi de la notification de changement de mot de passe: {e}")
        return False


def get_valid_token(token_string):
    """
    Récupère un token valide à partir de sa chaîne
    
    Args:
        token_string: La chaîne du token
    
    Returns:
        PasswordResetToken ou None si invalide/expiré
    """
    try:
        token = PasswordResetToken.objects.get(token=token_string)
        if token.is_valid():
            return token
        return None
    except PasswordResetToken.DoesNotExist:
        return None


def invalidate_all_user_sessions(user):
    """
    Invalide toutes les sessions actives d'un utilisateur
    Force la déconnexion de tous les appareils
    
    Args:
        user: Instance du modèle User
    """
    from django.contrib.sessions.models import Session
    from django.utils import timezone
    
    # Récupérer toutes les sessions actives
    sessions = Session.objects.filter(expire_date__gte=timezone.now())
    
    for session in sessions:
        data = session.get_decoded()
        if data.get('_auth_user_id') == str(user.id):
            session.delete()
