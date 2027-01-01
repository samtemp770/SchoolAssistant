#!/bin/bash
# Installation locale sans privilèges, aucun téléchargement.
set -euo pipefail
umask 077
[[ "$(id -u)" != 0 && "$(uname -s)" == Linux ]]
cd "$(dirname "$0")"
PY="${SCHOOL_PYTHON:-python3}"
BASE="$HOME/.local/opt/schoolassistant"
mkdir -p "$BASE/releases"
release="$(mktemp -d "$BASE/releases/v0.3.XXXXXXXX")"
for f in assistant.mjs test_auth.mjs school.py profiles.py test_school.py requirements.txt README.md SECURITY.md LICENSE webapp.py web.html web.css web.js pdf-view.js test_pdf_view.mjs login.html login.js passkeys.py passkey.js test_passkeys.py test_web.py assessment.py test_assessment.py documents.py; do
  [[ -f "$f" && ! -L "$f" ]]
  install -m 600 "$f" "$release/"
done
cd "$release"
"$PY" -m unittest -v
if command -v node >/dev/null && node -e 'if (+process.versions.node.split(".")[0]<20) process.exit(1)'; then
  node --test test_auth.mjs test_pdf_view.mjs
else
  echo "Node.js 20+ absent. Seul le module Python est validé sur cet hôte."
fi
if [[ -L "$BASE/current" ]]; then
  ln -sfnT "$(readlink "$BASE/current")" "$BASE/previous"
fi
ln -s "$release" "$release.link"
mv -Tf "$release.link" "$BASE/current"
echo "Version active : $release"
echo "Aucun service démarré, aucune session OAuth importée."
