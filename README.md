# SchoolAssistant

Outil en ligne de commande pour préparer des exercices de CP et de CM1.
Il génère deux PDF A4 par série, un sujet et son corrigé, et tient un historique SQLite.
Les exercices et la reconnaissance de texte fonctionnent hors ligne après installation.
Le client ChatGPT est facultatif et indépendant du générateur.
La transcription d’une photo ne produit pas encore d’exercices.

Lire les [consignes de sécurité](SECURITY.md) avant de créer des profils.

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

## Périmètre

Aucun service réseau ni clé requis. Le client ChatGPT facultatif est réservé à un usage personnel en ligne de commande. La PWA installable, Telegram, l’intégration scolaire et l’authentification par passkey restent à développer. La reconnaissance de photos est indépendante du générateur de conjugaison.

## Confidentialité

Utiliser des pseudonymes. Ne jamais déposer de photos, de données personnelles, de fichiers de configuration ou de jetons dans Git. Seuls les fichiers sources, documentation et configuration de cette version sont autorisés par défaut par .gitignore. Revoir la liste avant chaque ajout.

## Test personnel de ChatGPT sur Mac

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
`status` indique la présence du fichier local. `logout` demande la révocation de la session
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

## Licence

Le code de SchoolAssistant est distribué sous [licence MIT](LICENSE). Les dépendances et les services tiers conservent leurs propres conditions.

## Interface web privée (pilote)

Le pilote web utilise FastAPI et un tunnel SSH authentifié. Il doit écouter
uniquement sur 127.0.0.1:8765. Ne pas exposer directement le port HTTP.
La page de connexion utilise une session de 12 heures avec cookie HttpOnly.
L’interface peut être installée sur l’écran d’accueil via HTTPS, sans cache hors ligne ni passkey à ce stade.

Avec le compte système propriétaire des données et de son autorisation OAuth :

    export SCHOOL_FAMILY_DIR=/chemin/prive/family
    export SCHOOL_AUTH_DIR=/chemin/prive/oauth
    python webapp.py --parent parent1 --ai
    python webapp.py --parent parent2
    python -m uvicorn webapp:create_app --factory --host 127.0.0.1 --port 8765 --no-access-log

Les deux comptes peuvent consulter la bibliothèque et générer un exercice.
Seul le titulaire de l'autorisation OAuth doit disposer de l'option --ai.
Pour le second parent, prévoir un client OAuth distinct avant d'activer l'IA.
Ne pas utiliser --ai pour plusieurs personnes avec la même session.
Depuis un poste autorisé, ouvrir un tunnel SSH vers le port 8765 de l'hôte
puis accéder à http://127.0.0.1:8765. Les mots de passe doivent être distincts.
Pour utiliser Tailscale Serve en HTTPS, définir SCHOOL_HTTPS_ORIGIN avec
l’origine exacte https://nom-de-machine.nom-du-tailnet.ts.net. Les deux
origines autorisées sont vérifiées et le service reste en boucle locale. Ne pas utiliser Funnel.

Les photos sont traitées avec Tesseract et supprimées après reconnaissance.
La transcription doit être relue. Aucun texte OCR n'est envoyé automatiquement
à l'IA. Les réponses ChatGPT sont affichées sans historique à ce stade. Le
sélecteur de modèles interroge le catalogue du compte connecté et préfère
GPT-6 Luna s'il est proposé. Les évaluations PDF restent des exercices locaux
prédéfinis, selon le niveau. Pour les tests : python -m unittest -v.

## Évaluations personnalisées (IA)

Le parent autorisé peut préciser une matière, une notion ou coller le texte
relu d'une photo. Sélectionner 5 ou 10 questions, puis « Créer une évaluation
PDF ». La réponse JSON est contrôlée avant la création du sujet et du corrigé.
Les deux documents sont ajoutés à la bibliothèque privée avec un barème /20.
Le texte OCR est transféré à ChatGPT uniquement après confirmation explicite.
Les questions et corrigés de l'IA peuvent contenir des erreurs pédagogiques :
les relire avant impression. Le pilote accepte les questions textuelles,
pas les schémas ou tableaux complexes. Le rendu hébreu utilise Pillow avec
RAQM et la police DejaVu Sans. Les lignes contenant de l'hébreu sont
imprimables mais ne sont pas sélectionnables comme texte dans le PDF.

## Passkeys

Use the exact HTTPS hostname configured in SCHOOL_HTTPS_ORIGIN throughout
enrollment and sign-in. Keep the application private during enrollment.
Set SCHOOL_PASSKEY_MODE=setup only via local administrator configuration.
Install the pinned webauthn package, run the cryptographic tests, then sign in
with the existing parent password, enroll a passkey, sign out, and verify
the new passkey by signing back in. Repeat for every authorized parent.
The server stores public credentials and sign counters in passkeys.sqlite3
within the private family data directory.

Set SCHOOL_PASSKEY_MODE=only after every parent has verified a passkey.
The application refuses startup in this mode if an account has no tested
passkey; the password login API and further enrollment are disabled. The
private loopback origin is also disabled in this mode. A service restart
invalidates existing web sessions.

To recover or enroll an additional passkey, first disable external exposure,
keep access limited to the private network, then revert to setup mode
through the local administrator. Never publish setup mode. Do not copy
credentials across unrelated hostnames. A domain change requires enrolling
new passkeys. Backup of the private database and other family files remains
the administrator's responsibility.


## Cahier de devoirs local

Les parents peuvent ajouter manuellement un devoir ou un contrôle par profil,
avec sa date, sa matière et sa consigne, y compris depuis un texte OCR relu.
Le cahier est conservé dans `agenda.sqlite3` dans le répertoire familial déjà
protégé. Les parents peuvent le consulter, marquer une tâche terminée ou la
supprimer. La préparation d'une révision préremplit seulement l'assistant ;
aucun texte n'est envoyé automatiquement à ChatGPT. Aucun identifiant
ÉcoleDirecte, jeton, connexion automatisée ou écriture distante n'est utilisé.
Un éventuel connecteur officiel est une évolution séparée.


## Visionneuse PDF et impression

Installer le paquet Debian `poppler-utils` (commande `pdftoppm`).
Chaque PDF existant dispose d'une vue authentifiée : les pages sont rendues
localement en PNG à haute résolution (2600 pixels sur le côté long), sans
fichiers d'aperçu persistants. Le bouton Imprimer ouvre le dialogue du
navigateur une fois toutes les pages chargées, avec une mise en page A4.
Le PDF original reste téléchargeable ou ouvrable dans le lecteur natif.
L'impression nécessite une imprimante configurée sur l'appareil du parent.


## Pièces jointes et fiches de révision

Ajouter jusqu’à trois captures d'ÉcoleDirecte à un devoir (5 Mo par image,
8 Mo au total). Les images sont normalisées en JPEG dans la base familiale
et sont supprimées localement avec le devoir. L'assistant accepte jusqu'à
trois fichiers PDF, Word DOCX, texte UTF-8 ou images, 8 Mo chacun. La lecture
reste locale (Poppler, Tesseract et prlimit), jusqu'à 12 pages par PDF dont
6 pages sans texte, et 12 000 caractères agrégés. Relire le texte avant de
consentir à son envoi. Les fiches de révision PDF sont distinctes des
évaluations et des corrigés, et disposent de la même visionneuse.
