"""
Commande Django pour désactiver manuellement les comptes dont l'email a bouncé

Usage:
    python manage.py disable_bounced_emails email1@domain.com email2@domain.com
    
Exemple:
    python manage.py disable_bounced_emails amadoubousghghghso50@gmail.com monmail@gmail.com
"""

from django.core.management.base import BaseCommand
from accounts.bounce_handler import mark_email_as_bounced


class Command(BaseCommand):
    help = 'Désactive les comptes dont les emails ont généré un bounce'

    def add_arguments(self, parser):
        parser.add_argument(
            'emails',
            nargs='+',
            type=str,
            help='Liste des adresses email qui ont bouncé'
        )
        parser.add_argument(
            '--reason',
            type=str,
            default='550 5.1.1 Email inexistant',
            help='Raison du bounce (code SMTP)'
        )

    def handle(self, *args, **options):
        emails = options['emails']
        reason = options['reason']
        
        self.stdout.write(
            self.style.WARNING(
                f"\n{'='*60}\n"
                f"Traitement de {len(emails)} email(s) bouncé(s)\n"
                f"{'='*60}\n"
            )
        )
        
        disabled_count = 0
        not_found_count = 0
        
        for email in emails:
            self.stdout.write(f"\nTraitement de: {email}")
            
            if mark_email_as_bounced(email, reason):
                self.stdout.write(
                    self.style.SUCCESS(f"  ✅ Compte désactivé: {email}")
                )
                disabled_count += 1
            else:
                self.stdout.write(
                    self.style.WARNING(f"  ⚠️  Compte non trouvé ou déjà inactif: {email}")
                )
                not_found_count += 1
        
        self.stdout.write(
            self.style.SUCCESS(
                f"\n{'='*60}\n"
                f"📊 Résumé:\n"
                f"  • Comptes désactivés: {disabled_count}\n"
                f"  • Comptes non trouvés: {not_found_count}\n"
                f"  • Total traité: {len(emails)}\n"
                f"{'='*60}\n"
            )
        )
