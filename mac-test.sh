#!/bin/bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
[[ "$(uname -s)" == Darwin ]] || { echo "Test réservé à macOS"; exit 1; }
node -e 'if (+process.versions.node.split(".")[0]<22) process.exit(1)'
export SCHOOL_AUTH_DIR
SCHOOL_AUTH_DIR="$(mktemp -d "${TMPDIR:-/tmp}/schoolassistant.XXXXXXXX")"
cleanup() {
  if [[ -f "$SCHOOL_AUTH_DIR/session" ]]; then
    node assistant.mjs logout || echo "Vérifier la révocation dans les réglages ChatGPT."
  fi
  rm -rf -- "$SCHOOL_AUTH_DIR"
}
trap cleanup EXIT
trap 'exit 130' INT TERM
echo "Test local unique. Une question fictive sera envoyée avec le forfait connecté."
node assistant.mjs login
node assistant.mjs test
