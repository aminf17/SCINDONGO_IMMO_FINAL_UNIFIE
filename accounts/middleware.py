"""
Middleware pour gérer les erreurs de rate limiting (429)
"""
from django.shortcuts import render
from django.utils.deprecation import MiddlewareMixin
from django_ratelimit.exceptions import Ratelimited
from core.utils import audit_log


class RateLimitMiddleware(MiddlewareMixin):
    """
    Middleware pour intercepter les exceptions Ratelimited
    et afficher une page d'erreur personnalisée
    """
    
    def process_exception(self, request, exception):
        """
        Intercepte les exceptions Ratelimited et affiche une page 429
        
        Args:
            request: HttpRequest
            exception: Exception levée
        
        Returns:
            HttpResponse avec page d'erreur 429 ou None
        """
        if isinstance(exception, Ratelimited):
            # Créer un audit log de la tentative bloquée
            user = request.user if request.user.is_authenticated else None
            
            audit_log(
                actor=user,
                obj=user,
                action="rate_limit_exceeded",
                categorie="security",
                resultat="blocked",
                payload={
                    "path": request.path,
                    "method": request.method,
                    "rate_limit_key": getattr(exception, 'key', 'unknown')
                },
                request=request
            )
            
            # Retourner la page d'erreur 429
            return render(
                request,
                'accounts/rate_limited.html',
                {
                    'path': request.path,
                    'retry_after': getattr(exception, 'retry_after', 900)  # 15 min par défaut
                },
                status=429
            )
        
        # Laisser les autres exceptions être traitées normalement
        return None
