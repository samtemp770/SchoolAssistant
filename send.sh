#!/bin/bash
# Transfert des seuls fichiers du programme via SSH, depuis le poste personnel.
set -Eeuo pipefail
cd "$(dirname "$0")"
target="${1:?Indiquer utilisateur@adresse}"
[[ "$target" =~ ^[a-z_][a-z0-9_-]*@[a-zA-Z0-9.-]+$ ]]
python_path="${2:-python3}"
[[ "$python_path" == python3 || "$python_path" =~ ^/[a-zA-Z0-9_./-]+$ ]]
files=(school.py profiles.py test_school.py assistant.mjs test_auth.mjs requirements.txt README.md SECURITY.md LICENSE webapp.py web.html web.css web.js pdf-view.js test_pdf_view.mjs login.html login.js passkeys.py passkey.js test_passkeys.py test_web.py assessment.py test_assessment.py documents.py deploy.sh)
for file in "${files[@]}"; do [[ -f "$file" && ! -L "$file" ]]; done
COPYFILE_DISABLE=1 tar --format=ustar -cf - "${files[@]}" | ssh -T -o StrictHostKeyChecking=yes "$target" "export SCHOOL_PYTHON=$python_path &&" 'set -eu
umask 077
test "$(id -u)" != 0
test "$(uname -s)" = Linux
work=$(mktemp -d)
trap '\''rm -rf -- "$work"'\'' EXIT
tar --no-same-owner -xf - -C "$work"
cd "$work"
bash deploy.sh'
