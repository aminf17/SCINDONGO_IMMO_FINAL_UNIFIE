"""
Commande Django pour nettoyer les comptes non vérifiés depuis X jours

Les comptes créés mais jamais vérifiés sont suspects et encombrent la base de données.
Cette commande permet de les supprimer automatiquement.

Usage:
    python manage.py cleanup_unverified_accounts --days 7
    python manage.py cleanup_unverified_accounts --days 7 --dry-run  # Simulation
    
Exemple:
    # Supprimer les comptes non vérifiés depuis plus de 7 jours
    python manage.py cleanup_unverified_accounts --days 7
"""

from django.core.management.base import BaseCommand
from accounts.bounce_handler import get_unverified_accounts_older_than
from core.utils import audit_log


class Command(BaseCommand):
    help = 'Nettoie les comptes non vérifiés depuis X jours'

    def add_arguments(self, parser):
        parser.add_argument(
            '--days',
            type=int,
            default=7,
            help='Nombre de jours (par défaut: 7)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Mode simulation (ne supprime pas vraiment)'
        )

    def handle(self, *args, **options):
        days = options['days']
        dry_run = options['dry_run']
        
        # Récupérer les comptes
        accounts = get_unverified_accounts_older_than(days)
        count = accounts.count()
        
        self.stdout.write(
            self.style.WARNING(
                f"\n{'='*60}\n"
                f"Nettoyage des comptes non vérifiés depuis {days} jour(s)\n"
                f"Mode: {'SIMULATION' if dry_run else 'RÉEL'}\n"
                f"{'='*60}\n"
            )
        )
        
        if count == 0:
            self.stdout.write(
                self.style.SUCCESS(
                    "✅ Aucun compte à nettoyer."
                )
            )
            return
        
        self.stdout.write(
            self.style.WARNING(
                f"⚠️  {count} compte(s) non vérifié(s) trouvé(s):\n"
            )
        )
        
        for user in accounts:
            age_days = (user.date_joined.now() - user.date_joined).days
            self.stdout.write(
                f"  • {user.email} (créé il y a {age_days} jours)"
            )
        
        if dry_run:
            self.stdout.write(
                self.style.WARNING(
                    f"\n🔍 MODE SIMULATION - Aucune suppression effectuée\n"
                    f"Pour supprimer réellement, enlevez l'option --dry-run\n"
                )
            )
        else:
            # Demander confirmation
            confirm = input(f"\n⚠️  Voulez-vous VRAIMENT supprimer ces {count} compte(s) ? (oui/non): ")
            
            if confirm.lower() in ['oui', 'yes', 'y', 'o']:
                deleted_count = 0
                for user in accounts:
                    # Audit log avant suppression
                    audit_log(
                        actor=None,
                        obj=user,
                        action="account_deleted_unverified",
                        categorie="security",
                        resultat="success",
                        payload={
                            "email": user.email,
                            "age_days": (user.date_joined.now() - user.date_joined).days,
                            "auto_cleanup": True
                        },
                        request=None
                    )
                    
                    email = user.email
                    user.delete()
                    deleted_count += 1
                    self.stdout.write(
                        self.style.SUCCESS(f"  ✅ Supprimé: {email}")
                    )
                
                self.stdout.write(
                    self.style.SUCCESS(
                        f"\n{'='*60}\n"
                        f"📊 {deleted_count} compte(s) supprimé(s)\n"
                        f"{'='*60}\n"
                    )
                )
            else:
                self.stdout.write(
                    self.style.WARNING("\n❌ Opération annulée\n")
                )
