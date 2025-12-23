from .models import JournalAudit
from django.contrib.contenttypes.models import ContentType


def get_client_ip(request):
    """
    Récupère l'adresse IP du client depuis la requête.
    
    Prend en compte les proxies (X-Forwarded-For).
    
    Args:
        request: HttpRequest Django
    
    Returns:
        str: Adresse IP du client
    """
    x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
    if x_forwarded_for:
        ip = x_forwarded_for.split(',')[0].strip()
    else:
        ip = request.META.get('REMOTE_ADDR', '')
    return ip


def audit_log(actor, obj, action: str, payload: dict | None = None, request=None, categorie: str = "business", resultat: str = "success"):
    """
    Crée une entrée d'audit dans le journal
    
    Args:
        actor: L'utilisateur qui effectue l'action (peut être None)
        obj: L'objet concerné par l'action
        action: L'action effectuée (ex: "user_registered", "reservation_created")
        payload: Données supplémentaires en JSON
        request: La requête HTTP (pour IP, user-agent, etc.)
        categorie: La catégorie (security, business, system)
        resultat: Le résultat (success, failure, blocked)
    """
    payload = payload or {}
    ip = None
    ua = ""
    session_key = ""
    url_path = ""
    methode_http = ""
    
    if request is not None:
        ip = get_client_ip(request)
        ua = request.META.get('HTTP_USER_AGENT', '')
        session_key = request.session.session_key or ""
        url_path = request.path
        methode_http = request.method
    
    JournalAudit.objects.create(
        acteur=actor if actor and hasattr(actor, 'is_authenticated') and actor.is_authenticated else None,
        objet_type=obj.__class__.__name__ if obj else "System",
        objet_id=getattr(obj, "id", None),
        action=action,
        categorie=categorie,
        resultat=resultat,
        payload=payload,
        ip_address=ip,
        user_agent=ua,
        session_key=session_key,
        url_path=url_path,
        methode_http=methode_http,
    )
