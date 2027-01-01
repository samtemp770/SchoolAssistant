# Confidentialité et sécurité

## Limites de la version 0.3

Ce programme en ligne de commande s’utilise avec un compte système personnel.
Un profil classe les exercices. Il ne contrôle pas les droits de lecture.
Toute personne pouvant agir sous le même compte système peut consulter la
bibliothèque, les corrigés et les fichiers d’autorisation de ce compte.

- Utiliser des exemples fictifs pour les tests. Garder les données hors du dépôt.
- Réserver les répertoires au propriétaire (700), et les fichiers au propriétaire (600).
  Le chiffrement des disques et sauvegardes reste à la charge de l’administrateur.
- Utiliser des images de confiance. La transcription de la photo est affichée
  dans le terminal. Éviter les journaux et les terminaux partagés.
- Les PDF et l’historique sont conservés localement jusqu’à suppression.
  La commande de génération ne contacte aucun fournisseur.
- Le client ChatGPT facultatif transmet la question au fournisseur. Ne jamais
  envoyer de document nominatif, de secret ou de donnée sensible.
  Ne jamais mutualiser une session entre plusieurs personnes.
- La commande status indique uniquement la présence locale d’une session.
  Les tests automatisés simulent les requêtes. Le script mac-test.sh réalise,
  lui, un appel réel après consentement.

## Avant toute diffusion

Exporter uniquement les fichiers du programme depuis une révision vérifiée.
Inspecter l’archive dans un dossier vide, y compris les fichiers cachés.
Ne pas exporter de dossier .git, de configuration locale, d’historique SQLite,
de PDF, de photos ni de répertoire OAuth. Ne pas publier de copie de travail.

En cas d’exposition d’une session, retirer l’accès dans les réglages ChatGPT.
Supprimer le fichier local seul ne révoque pas l’autorisation. Signaler les
problèmes en privé au mainteneur avec une reproduction fictive, sans jeton,
URL de connexion, information personnelle ni copie de configuration réelle.

## Pilote web

Limiter l'écoute à la boucle locale et utiliser un tunnel SSH authentifié.
Ne pas publier ce port sur Internet ou sur un LAN. Tailscale Serve peut fournir
une origine HTTPS privée explicitement configurée. Les sessions sont conservées
en mémoire serveur (12 heures maximum), avec cookie HttpOnly et SameSite Strict,
Secure sur HTTPS, et déconnexion explicite. Aucun cache hors ligne de données.
Un redémarrage du service termine toutes les sessions web.
Les deux parents autorisés ont accès à tous les profils et corrigés.
Le hachage des mots de passe est salé avec scrypt. Le pilote ne remplace
pas un service HTTPS avec gestion indépendante des sessions et des passkeys.
Ne jamais envoyer automatiquement de texte OCR ou de document nominatif.

Passkeys use the py_webauthn library and require user verification,
a one-use expiring challenge, the configured HTTPS origin and RP ID,
and an account-bound credential. Registration requires an existing parent
session and is enabled only in private setup mode. Authentication challenges
are bound to a short-lived HttpOnly browser cookie. Only public keys are
retained. When passkey-only mode is enabled, password login and enrollment
are disabled at the server. Keep setup mode inaccessible from the public
internet. Public exposure increases the denial-of-service and application
attack surface even with passkeys.


## Cahier de devoirs local

L'agenda est accessible uniquement aux parents autorisés et utilise le
répertoire familial privé. Les profils séparent les entrées, sans limiter les
droits de lecture entre parents. La suppression de l'agenda est locale et
n'affecte aucun service scolaire. Aucun identifiant scolaire n'est demandé.
Inclure agenda.sqlite3 dans les sauvegardes chiffrées ; les suppressions locales
ne suppriment pas les sauvegardes existantes. Ne pas transmettre de données
personnelles à l'assistant.


Les aperçus PDF et leurs images sont soumis aux mêmes vérifications de session
et de profil que le téléchargement. Ils sont générés en mémoire par Poppler,
sans cache persistant, avec une limite de taille, de pages, de temps et de
concurrence. Maintenir le paquet système poppler-utils à jour.


Les captures de devoirs sont réencodées sans métadonnées et enregistrées
dans la base privée existante (plafond familial de 128 Mio), avec contrôle
du profil et suppression en cascade. Les fichiers de l'assistant sont lus
dans des répertoires temporaires privés avec tailles, pages, délais et limites
de processus. Les fichiers bruts ne sont jamais envoyés à ChatGPT ; seul le
texte relu et la demande explicite sont transmis avec consentement. Les
sauvegardes historiques peuvent conserver des captures supprimées.
