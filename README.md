# 🐦‍⬛ HUGINN — Agent IA de veille en sources ouvertes (OSINT)

Chaque lundi, HUGINN lit des flux RSS, choisit avec l'IA les articles utiles à une organisation, les résume en français et les envoie par mail. L'organisation et le domaine suivi sont décrits dans le secret `HUGINN_CRITERES`.

---

# PARTIE 1 — Comment ça fonctionne

```
GitHub Actions (lundi, avec un second déclenchement de secours)
    ├── 1. rss.py       Lit les sources et note pourquoi une source ne répond pas
    ├── 2. archiver.py  Écarte les articles déjà envoyés
    ├── 3. llm.py       Gemini choisit : 1 phare, jusqu'à 4 « À lire », jusqu'à 5 « En bref »
    ├── 4. rss.py       Lit le texte complet des articles retenus, cherche une photo
    ├── 5. llm.py       Gemini rédige titres et résumés, Python vérifie les nombres
    ├── 6. mailer.py    Envoie le mail
    └── 7. archiver.py  Archive l'édition sur GitHub Pages
```

**Photos.** Jamais obligatoires. Avec photo, elle s'affiche en grand (phare) ou en vignette (À lire). Sans photo, le phare montre un chiffre clé s'il y en a un, et les autres articles prennent toute la largeur.

**Contrôles automatiques.** L'IA renvoie des numéros d'articles : les liens viennent toujours du flux, jamais de l'IA. Un titre ou un résumé contenant un nombre absent de l'article est refusé.

```
config/sources.txt         👉 Sources RSS
templates/newsletter.html  Modèle du mail
templates/archive_index.html  Page d'archive
src/main.py                Enchaînement des étapes
src/sante.py               Diagnostic et alertes sur les sources
data/sources_etat.json     Compteur de pannes (automatique)
docs/                      Archives publiées (automatique)
```

---

# PARTIE 2 — Utiliser et modifier

## Lancer HUGINN à la main

**Actions → Revue Huginn → Run workflow**, puis choisir le mode :

| Mode | Effet |
|---|---|
| `test` | Vraie édition, envoyée à l'administrateur seul, sans archive |
| `sources` | Tableau de l'état de chaque source, sans mail |
| `envoi` | Édition envoyée à tout le monde et archivée |

## Secrets et variables

**Settings → Secrets and variables → Actions**

| Nom | Type | Description |
|---|---|---|
| `GEMINI_API_KEY` | Secret | Clé API Gemini — https://aistudio.google.com/apikey |
| `SMTP_USER` | Secret | Adresse Gmail d'envoi |
| `SMTP_PASSWORD` | Secret | Mot de passe d'application Gmail (16 caractères, sans espaces) |
| `RECIPIENTS` | Secret | Destinataires séparés par des virgules |
| `HUGINN_CRITERES` | Secret | Critères de sélection : ce que HUGINN garde, exclut et place en premier |
| `ADMIN_EMAIL` | Secret | Reçoit les tests et les alertes. Facultatif : à défaut, `SMTP_USER` |
| `GH_PAGES_URL` | Variable | URL GitHub Pages sans slash final |

## Sources

`config/sources.txt`, une ligne par source : `URL | Nom | langue | type`. Mettre `#` devant pour désactiver.
Après une modification, lancer le mode `sources` et lire le tableau. Une source en panne deux éditions de suite déclenche un mail à l'administrateur.

## Critères

Les critères sont dans le secret `HUGINN_CRITERES`, pour ne pas être lisibles dans le dépôt public. L'ordre de priorité, en haut du texte, décide de l'article phare.

GitHub n'affiche jamais un secret enregistré. **Garder une copie du texte hors du dépôt** (sur son ordinateur ou SharePoint), la modifier, puis recoller le texte entier dans le secret.

## Modèles d'IA

Liste `MODELES` dans `src/llm.py`. Si le premier ne répond pas, le suivant prend le relais.
Modèles arrêtés par Google : https://ai.google.dev/gemini-api/docs/deprecations

## Jour et heure

`.github/workflows/newsletter.yml`, lignes `cron` : `"minute heure * * jour"`, en heure UTC. GitHub peut avoir plusieurs heures de retard. Le second horaire sert de secours et ne renvoie jamais une édition déjà partie.

---

## Gérer les éditions archivées

Le numéro suivant est le plus grand numéro existant + 1. Les archives servent aussi de mémoire : supprimer une édition autorise HUGINN à renvoyer ses articles.

### Supprimer des éditions et réinitialiser le compteur

**Méthode rapide (GitHub Desktop) :**
1. Ouvrir le dossier local du repo
2. Aller dans `docs/editions/`
3. Supprimer les fichiers à retirer
4. Renommer les fichiers conservés : `YYYY-MM-DD-edition-001.html`, `YYYY-MM-DD-edition-002.html`...
5. Supprimer `docs/index.html`
6. Commit → Push
7. La prochaine exécution régénère `index.html` avec le bon compteur

**Méthode GitHub web :**
Ouvrir chaque fichier à supprimer → icône 🗑️ → commit (une opération par fichier)

---

## Générer un mot de passe d'application Gmail

Nécessaire si l'envoi échoue avec une erreur `535`.

1. Aller sur https://myaccount.google.com/apppasswords
2. Supprimer l'ancien mot de passe HUGINN si présent
3. Créer un nouveau → nommer `HUGINN`
4. Copier les 16 caractères **sans espaces**
5. Mettre à jour le secret `SMTP_PASSWORD` dans GitHub

---

## Dépannage

| Problème | Solution |
|---|---|
| Aucun mail reçu | Regarder l'onglet **Actions**. En cas d'échec, l'administrateur reçoit aussi l'erreur par mail |
| Erreur 535 SMTP | Regénérer le mot de passe d'application Gmail |
| « Aucun modèle Gemini n'a répondu » | Quota atteint (attendre le lendemain) ou modèles arrêtés (mettre à jour `MODELES`) |
| « Pas d'édition cette semaine » | Moins de 2 articles retenus : assouplir le secret `HUGINN_CRITERES` ou vérifier les sources |
| Page d'archive cassée | Supprimer `docs/index.html` et relancer |
| Couleurs incorrectes dans Outlook | Fichier → Options → Général → cocher « Ne jamais modifier la couleur des messages » |
| Photos non affichées | Ajouter l'adresse d'envoi aux contacts. Le mail reste lisible sans elles |

---

*Huginn — La pensée qui survole le monde.*
