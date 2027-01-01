#!/bin/bash
# Transfert des seuls fichiers du programme via SSH, depuis le poste personnel.
set -Eeuo pipefail
cd "$(dirname "$0")"
target="${1:?Indiquer utilisateur@adresse}"
[[ "$target" =~ ^[a-z_][a-z0-9_-]*@[a-zA-Z0-9.-]+$ ]]
files=(school.py test_school.py assistant.mjs test_auth.mjs requirements.txt README.md deploy.sh)
for file in "${files[@]}"; do [[ -f "$file" && ! -L "$file" ]]; done
COPYFILE_DISABLE=1 tar --format=ustar -cf - "${files[@]}" | ssh -T -o StrictHostKeyChecking=yes "$target" 'set -eu
umask 077
test "$(id -u)" != 0
test "$(uname -s)" = Linux
work=$(mktemp -d)
trap '\''rm -rf -- "$work"'\'' EXIT
tar --no-same-owner -xf - -C "$work"
cd "$work"
if test -x /opt/school-sam/.venv/bin/python; then
  export SCHOOL_PYTHON=/opt/school-sam/.venv/bin/python
fi
bash deploy.sh'
