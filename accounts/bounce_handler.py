"""
Gestion des bounces (emails rejetés) pour désactiver automatiquement les comptes invalides

Ce module permet de :
1. Détecter les comptes dont l'email a généré un bounce
2. Désactiver automatiquement ces comptes
3. Logger les événements dans l'audit

NOTE: Pour l'instant, c'est un système manuel/semi-automatique
Pour une automatisation complète, il faudrait :
- Utiliser l'API Gmail pour surveiller les bounces
- Ou migrer vers un service comme SendGrid/Mailgun qui gère ça automatiquement
"""

import logging
from django.contrib.auth import get_user_model
from core.utils import audit_log

User = get_user_model()
logger = logging.getLogger(__name__)


def mark_email_as_bounced(email, reason="550 5.1.1 Email inexistant"):
    """
    Marque un email comme ayant généré un bounce et désactive le compte
    
    Args:
        email (str): L'adresse email qui a bouncé
        reason (str): Raison du bounce (code SMTP)
    
    Returns:
        bool: True si un compte a été désactivé, False sinon
    """
    try:
        user = User.objects.get(email=email, is_active=True)
        
        # Désactiver le compte
        user.is_active = False
        user.save(update_fields=['is_active'])
        
        # Logger dans l'audit
        audit_log(
            actor=None,
            obj=user,
            action="account_disabled_bounce",
            categorie="security",
            resultat="success",
            payload={
                "email": email,
                "reason": reason,
                "auto_disabled": True
            },
            request=None
        )
        
        logger.warning(f"🚫 Compte désactivé automatiquement suite à un bounce: {email} - {reason}")
        return True
        
    except User.DoesNotExist:
        logger.info(f"ℹ️ Email bouncé mais compte non trouvé ou déjà inactif: {email}")
        return False
    except Exception as e:
        logger.error(f"❌ Erreur lors de la désactivation du compte pour {email}: {e}")
        return False


def check_and_disable_bounced_accounts(bounced_emails):
    """
    Traite une liste d'emails qui ont bouncé
    
    Args:
        bounced_emails (list): Liste de tuples (email, reason)
        Exemple: [
            ('test@gmail.com', '550 5.1.1 User unknown'),
            ('fake@yahoo.com', '550 5.1.1 User unknown'),
        ]
    
    Returns:
        dict: Statistiques de traitement
    """
    stats = {
        'total': len(bounced_emails),
        'disabled': 0,
        'not_found': 0,
        'errors': 0
    }
    
    for email, reason in bounced_emails:
        try:
            if mark_email_as_bounced(email, reason):
                stats['disabled'] += 1
            else:
                stats['not_found'] += 1
        except Exception as e:
            stats['errors'] += 1
            logger.error(f"❌ Erreur lors du traitement de {email}: {e}")
    
    logger.info(
        f"📊 Traitement des bounces terminé: "
        f"{stats['disabled']} comptes désactivés, "
        f"{stats['not_found']} non trouvés, "
        f"{stats['errors']} erreurs"
    )
    
    return stats


def get_unverified_accounts_older_than(days=7):
    """
    Récupère les comptes non vérifiés depuis X jours
    Ces comptes sont suspects et peuvent être nettoyés
    
    Args:
        days (int): Nombre de jours
    
    Returns:
        QuerySet: Comptes non vérifiés
    """
    from django.utils import timezone
    from datetime import timedelta
    
    cutoff_date = timezone.now() - timedelta(days=days)
    
    return User.objects.filter(
        is_active=True,
        email_verified=False,
        date_joined__lt=cutoff_date
    )


# NOTE: Pour automatiser complètement, il faudrait :
# 1. Créer une tâche Celery qui surveille la boîte email
# 2. Parser les emails de bounce (Mail Delivery Subsystem)
# 3. Extraire les adresses email et les raisons
# 4. Appeler check_and_disable_bounced_accounts()
#
# Exemple de tâche Celery (à implémenter plus tard) :
# 
# @celery_app.task
# def check_gmail_bounces():
#     """Vérifie les bounces dans la boîte Gmail via API"""
#     from gmail_api import get_bounce_emails  # À implémenter
#     bounced = get_bounce_emails()
#     stats = check_and_disable_bounced_accounts(bounced)
#     return stats
