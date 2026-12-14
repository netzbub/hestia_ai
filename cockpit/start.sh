#!/bin/zsh
# Startet das hestia-Cockpit.
# Das Kennwort aus dem macOS-Schlüsselbund (Eintrag "hestia-cockpit") gilt nur beim allerersten Start. Danach änderst du es in der
# Oberfläche, und die Änderung bleibt. Verloren? Dann: start.sh zuruecksetzen (setzt es einmal auf den Schlüsselbund-Wert).
set -e
cd "${0:A:h}"
if ! security find-generic-password -s hestia-cockpit -a hestia >/dev/null 2>&1; then
  security add-generic-password -s hestia-cockpit -a hestia -w "$(openssl rand -base64 24 | tr -d '/+=')"
  echo "Kennwort neu im Schlüsselbund angelegt (Eintrag hestia-cockpit)."
fi
mkdir -p data
[[ -f data/config.yaml ]] || cp config.yaml data/config.yaml
if [[ ! -f data/database.sqlite || "$1" == zuruecksetzen ]]; then
  export HESTIA_COCKPIT_PASSWORT="$(security find-generic-password -s hestia-cockpit -a hestia -w)"
  echo "Administrator-Kennwort wird auf den Wert im Schlüsselbund gesetzt (Eintrag hestia-cockpit)."
fi
docker compose -f compose.yml up -d --force-recreate
docker ps --filter name="^hestia-cockpit$" --format "Container: {{.Names}}  {{.Status}}  {{.Ports}}"
echo "Oberfläche: http://localhost:8090  (Benutzer: admin)"
