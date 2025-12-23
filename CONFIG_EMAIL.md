# Configuration de l'envoi d'emails - SCINDONGO Immo

## Problème actuel
Les emails de vérification sont affichés dans la console Docker mais **ne sont PAS envoyés réellement** aux utilisateurs.

## Solution : Configurer l'envoi SMTP

### Option 1 : Gmail (Recommandé pour les tests)

#### Étape 1 : Créer un mot de passe d'application Gmail

1. **Activez la validation en 2 étapes** sur votre compte Gmail :
   - Allez sur https://myaccount.google.com/security
   - Cliquez sur "Validation en 2 étapes"
   - Suivez les instructions pour l'activer

2. **Générez un mot de passe d'application** :
   - Allez sur https://myaccount.google.com/apppasswords
   - Sélectionnez "Mail" comme application
   - Sélectionnez "Autre" comme appareil et nommez-le "SCINDONGO Immo"
   - Cliquez sur "Générer"
   - **COPIEZ** le mot de passe de 16 caractères (exemple: `abcd efgh ijkl mnop`)

#### Étape 2 : Configurer le fichier `.env`

Éditez le fichier `.env` à la racine du projet et modifiez ces lignes :

```env
# Commentez cette ligne (mode développement) :
# EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend

# Décommentez et configurez ces lignes :
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=votre-email@gmail.com
EMAIL_HOST_PASSWORD=abcd efgh ijkl mnop
DEFAULT_FROM_EMAIL=SCINDONGO Immo <votre-email@gmail.com>
```

**⚠️ IMPORTANT** : 
- Remplacez `votre-email@gmail.com` par votre vrai email Gmail
- Remplacez `abcd efgh ijkl mnop` par le mot de passe d'application (sans espaces : `abcdefghijklmnop`)
- N'utilisez PAS votre mot de passe Gmail normal, utilisez le mot de passe d'application !

#### Étape 3 : Redémarrer le serveur

```bash
cd /home/amanstou/SCINDONGO_IMMO_FINAL_UNIFIE
docker-compose restart web
```

#### Étape 4 : Tester

1. Allez sur http://localhost:8000/comptes/register/
2. Inscrivez-vous avec une vraie adresse email
3. Vérifiez votre boîte de réception (et les spams !)

---

### Option 2 : Mailhog (Serveur SMTP de test local)

Si vous voulez tester sans configurer Gmail, utilisez Mailhog :

#### Étape 1 : Ajouter Mailhog au `docker-compose.yml`

Ajoutez ce service dans `docker-compose.yml` :

```yaml
  mailhog:
    image: mailhog/mailhog
    ports:
      - "1025:1025"  # SMTP server
      - "8025:8025"  # Web UI
```

#### Étape 2 : Configurer `.env`

```env
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=mailhog
EMAIL_PORT=1025
EMAIL_USE_TLS=False
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
DEFAULT_FROM_EMAIL=noreply@scindongo.com
```

#### Étape 3 : Redémarrer

```bash
docker-compose up -d
```

#### Étape 4 : Voir les emails

Ouvrez http://localhost:8025 pour voir tous les emails envoyés.

---

## Vérification

Pour vérifier que la configuration fonctionne :

```bash
# Voir les logs du conteneur web
docker-compose logs -f web

# Si vous voyez "Email sent successfully" au lieu de l'email dans la console, ça marche !
```

---

## Résolution de problèmes

### Erreur : "SMTPAuthenticationError"
- Vérifiez que vous utilisez le mot de passe d'application (pas le mot de passe Gmail)
- Vérifiez que la validation en 2 étapes est activée

### Erreur : "SMTPServerDisconnected"
- Vérifiez EMAIL_HOST, EMAIL_PORT
- Vérifiez votre connexion Internet

### Email non reçu
- Vérifiez les spams
- Vérifiez les logs : `docker-compose logs web | grep -i email`
- Vérifiez que EMAIL_BACKEND est bien sur `smtp.EmailBackend`

---

## Mode Production

Pour la production, utilisez un service d'emailing professionnel :
- **SendGrid** (gratuit jusqu'à 100 emails/jour)
- **Mailgun** (gratuit jusqu'à 10 000 emails/mois)
- **Amazon SES** (très économique)
- **Mailjet**, **Postmark**, etc.

Configuration similaire, changez juste EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD.
