# SchoolAssistant

## 0.3 — Profils locaux et additions CP

Créer hors du dépôt un dossier privé (700) et un fichier profils.json (600)
appartenant à l’utilisateur exécutant le programme. Exemple fictif :

```json
[{"name":"A","level":"CP"},{"name":"B","level":"CM1"}]
```

```sh
umask 077
python profiles.py --config "$HOME/.config/schoolassistant/profils.json" --profil A --data "$HOME/.local/share/schoolassistant"
python school.py --profil a --historique
```

Le profil CP produit dix additions de somme inférieure ou égale à 10.
Le profil CM1 produit dix conjugaisons. Chaque série comporte deux PDF séparés.
Les clés de l’historique des profils sont en minuscules. Les documents ne portent
pas le pseudonyme. Le fichier et la base contiennent des données privées.
Les profils ne gèrent pas les droits des parents. Les tests utilisent des exemples fictifs.

## Préparation de la diffusion

Le code est en préparation. La licence proposée est MIT, à confirmer avant publication.
Exporter uniquement les fichiers suivis de cette version, sans historique Git.
Ne jamais inclure les données de travail, les identifiants ou les paramètres de déploiement.
Ne pas transmettre d’informations personnelles dans les rapports de bugs.

Module pédagogique pour parents, en ligne de commande. Fonctionne hors ligne une fois les dépendances installées. Génère dix questions de conjugaison CM1 (présent et imparfait), un corrigé séparé et un historique SQLite par pseudonyme. Le mode photo affiche le texte reconnu par Tesseract et ne génère pas encore de questions à partir de ce texte.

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

Aucun service réseau ni clé requis. Le client ChatGPT facultatif est réservé à un usage personnel en ligne de commande. La PWA, Telegram, l’intégration scolaire et l’authentification des parents restent à développer. La reconnaissance de photos est indépendante du générateur de conjugaison.

## Confidentialité

Utiliser des pseudonymes. Ne jamais déposer de photos, de données personnelles, de fichiers de configuration ou de jetons dans Git. Seuls les fichiers sources, documentation et configuration de cette version sont autorisés par défaut par .gitignore. Revoir la liste avant chaque ajout. Aucune licence de redistribution n’a encore été choisie.

## 0.2 — Test personnel de ChatGPT sur Mac

Node.js 22+ déjà installé. Depuis la racine du projet, lancer `bash mac-test.sh`.
Utiliser un compte éligible et vérifier les autorisations demandées dans le navigateur.
Le script ouvre un rappel HTTP temporaire sur 127.0.0.1, vérifie la signature de
l’identité avec les clés OpenAI et contrôle la permission d’utiliser le forfait.
Il choisit le premier modèle visible, sauf si SCHOOL_MODEL est défini.
Une seule question fictive est envoyée au modèle. Ce test consomme le quota
du compte connecté. Aucune clé API ou autre fournisseur n’est utilisé.

Le test demande la révocation de la session renouvelable et supprime son dossier
temporaire en sortie normale. Cela ne supprime pas l’inscription de l’application
sur le compte, les traces du navigateur ou un éventuel dossier après un arrêt brutal.
Gérer les accès et limites dans https://chatgpt.com/settings/usage.
En cas de doute, révoquer manuellement l’autorisation. Ne jamais communiquer
de lien de connexion, jeton ou fichier de session.

### Client persistant facultatif

Pour un seul adulte sur sa machine personnelle, utiliser séparément
`node assistant.mjs login`, puis `node assistant.mjs test` ou
`node assistant.mjs ask` (question sur l’entrée standard, Ctrl-D pour terminer).
`status` indique la présence du fichier local. `logout` révoque la session
et retire les jetons. Les jetons sont stockés en clair sous permissions
Unix 0600 dans ~/.local/share/schoolassistant/oauth (0700). Protéger le
disque et les sauvegardes. Une erreur de renouvellement peut nécessiter une
reconnexion. En cas d’arrêt brutal, supprimer le dossier vide busy uniquement
après avoir vérifié que le client est arrêté. Ne jamais partager la session.
Le client ne récupère pas les souvenirs ni les conversations de ChatGPT.
Ne transmettre aucune donnée sensible. Tests hors ligne : node --test test_auth.mjs.

### Déploiement Linux de la partie locale

Après vérification des sources, lancer en utilisateur non privilégié :
`SCHOOL_PYTHON=/chemin/venv/bin/python bash deploy.sh`.
Le script vérifie les dépendances existantes par les tests, copie uniquement
le code et active une version sous ~/.local/opt/schoolassistant/current.
Si une version précédente existe, revenir en arrière avec :

    cd ~/.local/opt/schoolassistant
    test -L previous && ln -sfnT "$(readlink previous)" current

Aucun transfert d’identifiants. Le déploiement ne démarre pas de serveur.
Le succès du test local ne valide pas l’accès au forfait depuis un service
privé distant. Ne proposer cet accès que pour une application éligible.
Documentation : https://developers.openai.com/siwc/token-sharing-open-source

Pour envoyer ces fichiers par SSH depuis le Mac : `bash send.sh utilisateur@adresse`.
La clé de l’hôte doit déjà être connue. Le script utilise le compte distant
indiqué, un répertoire temporaire et un environnement Python existant
accessible via python3. Ajouter le chemin absolu de l’interpréteur distant en deuxième argument pour utiliser un environnement virtuel. Le fichier de session local est exclu du transfert.
