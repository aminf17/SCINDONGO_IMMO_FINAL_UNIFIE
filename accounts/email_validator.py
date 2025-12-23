"""
Validateur d'email avec vérification DNS des domaines et patterns suspects
"""
import dns.resolver
import re


def check_email_syntax_strict(email):
    """
    Vérifie strictement la syntaxe de l'email pour détecter les patterns suspects
    
    Args:
        email (str): L'adresse email à vérifier
    
    Returns:
        tuple: (bool, str) - (est_valide, code_erreur)
    """
    # Pattern d'emails suspects ou de test
    suspicious_patterns = [
        r'^test@',           # Emails commençant par "test"
        r'^admin@',          # Emails commençant par "admin"
        r'^info@',           # Emails commençant par "info"  
        r'^contact@',        # Emails commençant par "contact"
        r'^noreply@',        # Emails commençant par "noreply"
        r'^exemple@',        # Emails commençant par "exemple"
        r'^example@',        # Emails commençant par "example"
        r'^\d+@',            # Emails commençant uniquement par des chiffres
        r'^[a-z]{1,2}@',     # Emails avec 1-2 lettres seulement (a@, ab@)
    ]
    
    email_lower = email.lower()
    local_part = email.split('@')[0]
    
    # Vérifier les patterns suspects
    for pattern in suspicious_patterns:
        if re.match(pattern, email_lower):
            return False, "email_suspect"
    
    # Vérifier qu'il y a au moins 3 caractères avant le @
    if len(local_part) < 3:
        return False, "email_trop_court"
    
    # NOUVEAU : Détecter les répétitions suspectes
    # Pattern 1: Caractères répétés 4+ fois (aaaa, 1111, xxxx, ghghghgh)
    if re.search(r'(.)\1{3,}', local_part):
        return False, "email_suspect_repetition"
    
    # Pattern 2: Sous-chaînes répétées (ghgh, pkgpkg, 123123)
    # Cherche une sous-chaîne de 2-4 caractères répétée 2+ fois
    if re.search(r'(.{2,4})\1{1,}', local_part):
        return False, "email_suspect_repetition"
    
    # Pattern 3: Trop de chiffres à la fin (ex: 123456789)
    if re.search(r'\d{6,}$', local_part):
        return False, "email_suspect_chiffres"
    
    # Pattern 4: Séquences aléatoires communes
    random_sequences = [
        'qwerty', 'asdf', 'zxcv', 'azerty',  # Clavier
        'abcd', '1234', 'aaaa', 'bbbb',      # Séquences simples
        'xyz', 'xxx', 'yyy', 'zzz',          # Caractères répétés
        'pkg', 'tmp', 'temp', 'fake',        # Mots suspects
    ]
    for seq in random_sequences:
        if seq in local_part.lower():
            return False, "email_suspect_sequence"
    
    # Pattern 5: Trop court mais avec nom de domaine valide (ex: "a@gmail.com")
    # On a déjà vérifié len < 3, mais ajoutons une vérification pour les noms trop simples
    if len(local_part) < 5 and not re.match(r'^[a-z]+[0-9]*$', local_part):
        return False, "email_trop_court"
    
    return True, None


def validate_email_domain(email):
    """
    Valide le domaine d'une adresse email en vérifiant:
    1. Le format de l'email
    2. L'existence du domaine
    3. La présence d'enregistrements MX (serveurs mail)
    
    Args:
        email (str): L'adresse email à valider
    
    Returns:
        tuple: (bool, str) - (est_valide, code_erreur)
            code_erreur peut être:
            - None si valide
            - "format_invalide" si le format est incorrect
            - "domaine_inexistant" si le domaine n'existe pas
            - "domaine_sans_mx" si le domaine n'a pas de serveur mail
    """
    # Vérifier le format basique de l'email
    email_pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    if not re.match(email_pattern, email):
        return False, "format_invalide"
    
    # Extraire le domaine
    try:
        domain = email.split('@')[1]
    except IndexError:
        return False, "format_invalide"
    
    # Vérifier l'existence du domaine et de ses enregistrements MX
    try:
        # Essayer de résoudre les enregistrements MX
        mx_records = dns.resolver.resolve(domain, 'MX')
        
        # Si on arrive ici, le domaine existe et a des serveurs mail
        if not mx_records:
            return False, "domaine_sans_mx"
        
        return True, None
        
    except dns.resolver.NXDOMAIN:
        # Le domaine n'existe pas
        return False, "domaine_inexistant"
    
    except dns.resolver.NoAnswer:
        # Le domaine existe mais n'a pas d'enregistrements MX
        return False, "domaine_sans_mx"
    
    except dns.resolver.Timeout:
        # Timeout - on accepte quand même pour ne pas bloquer l'utilisateur
        # mais c'est suspect
        return True, None
    
    except Exception:
        # Autres erreurs - on accepte par défaut pour ne pas bloquer
        return True, None


def get_error_message(error_code):
    """
    Retourne un message d'erreur en français pour un code d'erreur donné
    
    Args:
        error_code (str): Code d'erreur de validate_email_domain
    
    Returns:
        str: Message d'erreur en français
    """
    messages = {
        "format_invalide": "Format d'email invalide.",
        "domaine_inexistant": "Ce domaine n'existe pas. Veuillez vérifier l'orthographe.",
        "domaine_sans_mx": "Ce domaine ne peut pas recevoir d'emails.",
        "email_suspect": "Cette adresse email semble être une adresse de test. Veuillez utiliser votre adresse email personnelle.",
        "email_trop_court": "L'adresse email est trop courte. Veuillez utiliser une adresse email valide.",
        "email_suspect_repetition": "Cette adresse email contient des caractères répétitifs suspects. Veuillez utiliser votre vraie adresse email.",
        "email_suspect_chiffres": "Cette adresse email contient trop de chiffres. Veuillez utiliser votre adresse email personnelle.",
        "email_suspect_sequence": "Cette adresse email semble invalide. Veuillez utiliser votre adresse email personnelle.",
    }
    return messages.get(error_code, "Erreur de validation de l'email.")


# Liste des domaines email courants autorisés
ALLOWED_EMAIL_DOMAINS = [
    'gmail.com',
    'hotmail.com',
    'outlook.com',
    'yahoo.com',
    'yahoo.fr',
    'live.com',
    'icloud.com',
    'mail.com',
    'protonmail.com',
    'aol.com',
    'orange.fr',
    'free.fr',
    'laposte.net',
    'sfr.fr',
    'wanadoo.fr',
]

# Liste des domaines temporaires/jetables (à bloquer)
DISPOSABLE_EMAIL_DOMAINS = [
    'tempmail.com',
    'temp-mail.org',
    'guerrillamail.com',
    'mailinator.com',
    '10minutemail.com',
    'throwaway.email',
    'yopmail.com',
    'maildrop.cc',
]


def is_allowed_domain(email):
    """
    Vérifie si le domaine de l'email est dans la liste des domaines autorisés
    
    Args:
        email (str): L'adresse email à vérifier
    
    Returns:
        bool: True si le domaine est autorisé
    """
    try:
        domain = email.split('@')[1].lower()
        return domain in ALLOWED_EMAIL_DOMAINS
    except IndexError:
        return False


def is_disposable_domain(email):
    """
    Vérifie si le domaine de l'email est un service jetable
    
    Args:
        email (str): L'adresse email à vérifier
    
    Returns:
        bool: True si le domaine est jetable (à bloquer)
    """
    try:
        domain = email.split('@')[1].lower()
        return domain in DISPOSABLE_EMAIL_DOMAINS
    except IndexError:
        return False
