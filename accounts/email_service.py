import secrets
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from django.utils import timezone
from django.conf import settings
from django.urls import reverse

logger = logging.getLogger(__name__)

def generate_verification_token():
    return secrets.token_urlsafe(32)

def send_verification_email(user, request):
    """
    Génère un token de vérification et envoie un email à l'utilisateur
    Utilise smtplib directement pour capturer les erreurs 550 5.1.1 en temps réel
    
    Args:
        user: Instance de User
        request: HttpRequest pour construire l'URL absolue
    
    Returns:
        dict: {
            'success': bool,
            'error_code': str (optionnel),
            'error_message': str (optionnel)
        }
    """
    try:
        token = generate_verification_token()
        user.email_verification_token = token
        user.email_verification_sent_at = timezone.now()
        user.save(update_fields=["email_verification_token", "email_verification_sent_at"])
        
        verification_url = request.build_absolute_uri(
            reverse("verify_email", args=[token])
        )
        
        subject = "Vérifiez votre adresse email - SCINDONGO Immo"
        message_text = f"""Bonjour {user.first_name},

Merci de vous être inscrit sur SCINDONGO Immo !

Pour activer votre compte, veuillez cliquer sur le lien suivant :
{verification_url}

Ce lien est valide pendant 24 heures.

Si vous n'avez pas créé de compte, vous pouvez ignorer cet email.

Cordialement,
L'équipe SCINDONGO Immo
"""
        
        # Mode console (développement)
        if settings.EMAIL_BACKEND == 'django.core.mail.backends.console.EmailBackend':
            logger.warning(
                f"⚠️  EMAIL MODE CONSOLE : L'email de vérification pour {user.email} "
                f"a été affiché dans les logs Docker, PAS envoyé réellement."
            )
            print("\n" + "="*80)
            print("⚠️  MODE DÉVELOPPEMENT : EMAIL NON ENVOYÉ")
            print("="*80)
            print(f"Destinataire: {user.email}")
            print(f"Sujet: {subject}")
            print(f"Message:\n{message_text}")
            print("="*80 + "\n")
            return {'success': True}
        
        # Mode SMTP réel - Envoi direct avec smtplib pour capturer les erreurs
        try:
            # Créer le message
            msg = MIMEMultipart('alternative')
            msg['Subject'] = subject
            msg['From'] = settings.DEFAULT_FROM_EMAIL
            msg['To'] = user.email
            
            # Ajouter le contenu texte
            part = MIMEText(message_text, 'plain', 'utf-8')
            msg.attach(part)
            
            # Connexion SMTP avec timeout long pour attendre la réponse complète de Gmail
            # Gmail peut prendre jusqu'à 30-45s pour rejeter une adresse inexistante
            server = smtplib.SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=60)
            server.set_debuglevel(0)  # Mettre à 1 pour debug
            
            # TLS
            if settings.EMAIL_USE_TLS:
                server.starttls()
            
            # Authentification
            if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD:
                server.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
            
            # ENVOI - C'est ici que l'erreur 550 5.1.1 sera levée si l'email n'existe pas
            server.sendmail(
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                msg.as_string()
            )
            
            server.quit()
            
            logger.info(f"✅ Email de vérification envoyé avec succès à {user.email}")
            return {'success': True}
            
        except smtplib.SMTPRecipientsRefused as e:
            # e.recipients est un dict: {email: (code, message)}
            error_details = str(e)
            logger.error(f"❌ Adresse email rejetée par le serveur SMTP: {user.email} - {error_details}")
            
            # Analyser le code d'erreur SMTP
            # 550 5.1.1 = adresse inexistante (User unknown)
            # 550 5.7.1 = adresse refusée (Policy rejection)
            # 554 = transaction failed
            
            if '550' in error_details and '5.1.1' in error_details:
                # Adresse email n'existe pas
                logger.warning(f"🚫 Email inexistant détecté: {user.email}")
                return {
                    'success': False,
                    'error_code': 'email_not_exist',
                    'error_message': (
                        "Cette adresse email n'existe pas. "
                        "Veuillez vérifier l'orthographe de votre adresse email."
                    )
                }
            elif '550' in error_details and '5.7.1' in error_details:
                # Adresse refusée par politique
                logger.warning(f"🚫 Email refusé par politique: {user.email}")
                return {
                    'success': False,
                    'error_code': 'email_rejected',
                    'error_message': (
                        "Cette adresse email a été refusée par le serveur de messagerie. "
                        "Veuillez utiliser une autre adresse email."
                    )
                }
            elif '554' in error_details:
                # Transaction échouée
                logger.warning(f"🚫 Transaction SMTP échouée: {user.email}")
                return {
                    'success': False,
                    'error_code': 'smtp_transaction_failed',
                    'error_message': (
                        "L'envoi de l'email a échoué. "
                        "Veuillez vérifier votre adresse email ou réessayer plus tard."
                    )
                }
            else:
                # Autre erreur de rejet
                return {
                    'success': False,
                    'error_code': 'smtp_rejected',
                    'error_message': (
                        "Votre adresse email a été rejetée par le serveur de messagerie. "
                        "Veuillez utiliser une autre adresse email."
                    )
                }
        
        except smtplib.SMTPSenderRefused as e:
            # L'expéditeur a été refusé (problème de configuration)
            logger.error(f"❌ Expéditeur refusé par le serveur SMTP: {e}")
            return {
                'success': False,
                'error_code': 'sender_rejected',
                'error_message': (
                    "Erreur de configuration du serveur d'email. "
                    "Veuillez contacter l'administrateur."
                )
            }
        
        except smtplib.SMTPDataError as e:
            # Erreur dans les données de l'email
            logger.error(f"❌ Erreur de données SMTP: {e}")
            return {
                'success': False,
                'error_code': 'smtp_data_error',
                'error_message': (
                    "Erreur lors de l'envoi de l'email. "
                    "Veuillez réessayer."
                )
            }
        
        except smtplib.SMTPException as e:
            logger.error(f"❌ Erreur SMTP lors de l'envoi à {user.email}: {e}")
            return {
                'success': False,
                'error_code': 'smtp_error',
                'error_message': (
                    "Erreur lors de l'envoi de l'email. "
                    "Veuillez réessayer dans quelques instants."
                )
            }
        
        except Exception as e:
            logger.error(f"❌ Erreur inattendue lors de l'envoi SMTP à {user.email}: {e}")
            return {
                'success': False,
                'error_code': 'smtp_connection_error',
                'error_message': (
                    "Impossible de se connecter au serveur d'email. "
                    "Veuillez réessayer plus tard."
                )
            }
        
    except Exception as e:
        logger.error(f"❌ Erreur lors de la préparation de l'email pour {user.email}: {e}")
        return {
            'success': False,
            'error_code': 'unknown_error',
            'error_message': (
                "Une erreur inattendue s'est produite. "
                "Veuillez réessayer plus tard."
            )
        }


def is_verification_token_valid(user, token):
    if not user.email_verification_token or user.email_verification_token != token:
        return False
    if not user.email_verification_sent_at:
        return False
    delta = timezone.now() - user.email_verification_sent_at
    return delta.total_seconds() < 86400

def send_welcome_email(user):
    """
    Envoie un email de bienvenue après vérification
    
    Args:
        user: Instance de User
    
    Returns:
        bool: True si l'email a été envoyé avec succès, False sinon
    """
    try:
        subject = "Bienvenue sur SCINDONGO Immo !"
        message = f"""Bonjour {user.first_name},

Votre adresse email a été vérifiée avec succès !

Vous pouvez maintenant accéder à toutes les fonctionnalités de SCINDONGO Immo.

Cordialement,
L'équipe SCINDONGO Immo
"""
        
        send_mail(
            subject, 
            message, 
            settings.DEFAULT_FROM_EMAIL, 
            [user.email],
            fail_silently=False
        )
        
        return True
        
    except Exception as e:
        print(f"Erreur lors de l'envoi de l'email de bienvenue: {e}")
        return False

