# SchoolAssistant

Version 0.1 pour parents, en ligne de commande. Fonctionne hors ligne une fois les dépendances installées. Génère dix questions de conjugaison CM1 (présent et imparfait), un corrigé séparé et un historique SQLite par pseudonyme. Le mode photo affiche le texte reconnu par Tesseract et ne génère pas encore de questions à partir de ce texte.

## Démarrage (Linux, Python 3.11+)

Exécuter avec un compte non privilégié. Pour la lecture des photos, installer Tesseract et les données fra et heb via la distribution.

```sh
python3 -m venv ~/.venvs/schoolassistant
. ~/.venvs/schoolassistant/bin/activate
pip install -r requirements.txt
python -m unittest -v
python school.py --profil demo
python school.py --profil demo --historique
python school.py --photo /chemin/vers/lecon.jpg --langue fra+heb
```

Le dossier affiché contient evaluation.pdf et corrige.pdf. L’historique s’utilise après la première génération. Par défaut les données sont sous ~/.local/share/schoolassistant. Pour changer le répertoire, ajouter --data avec un chemin privé hors du dépôt (mode 700). Sauvegarder ce dossier complet. Les profils organisent les documents au sein du compte système et ne constituent pas une séparation des droits d’accès. Vérifier les transcriptions, notamment manuscrites.

## Périmètre

Aucun service réseau ni clé requis. OAuth, assistant IA, PWA, Telegram, intégration scolaire et authentification des parents restent à développer. La reconnaissance de photos est indépendante du générateur de conjugaison.

## Confidentialité

Utiliser des pseudonymes. Ne jamais déposer de photos, de données personnelles, de fichiers de configuration ou de jetons dans Git. Seuls les cinq fichiers sources, documentation et configuration de cette version sont autorisés par défaut par .gitignore. Revoir la liste avant chaque ajout. Aucune licence de redistribution n’a encore été choisie.
