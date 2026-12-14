#!/bin/zsh
# Startet das hestia-Cockpit.
# Das Kennwort aus dem macOS-Schlüsselbund (Eintrag "hestia-cockpit") gilt nur beim allerersten Start. Danach änderst du es in der
# Oberfläche, und die Änderung bleibt. Es gibt bewusst keinen Weg, es von hier aus zurückzusetzen.
set -e
cd "${0:A:h}"
mkdir -p data
[[ -f data/config.yaml ]] || cp config.yaml data/config.yaml
if [[ ! -f data/database.sqlite ]]; then
  if ! security find-generic-password -s hestia-cockpit -a hestia >/dev/null 2>&1; then
    security add-generic-password -s hestia-cockpit -a hestia -w "$(openssl rand -base64 24 | tr -d '/+=')"
    echo "Startkennwort im Schlüsselbund angelegt (Eintrag hestia-cockpit). Ändere es nach dem ersten Anmelden."
  fi
  export HESTIA_COCKPIT_PASSWORT="$(security find-generic-password -s hestia-cockpit -a hestia -w)"
fi
docker compose -f compose.yml up -d --force-recreate
docker ps --filter name="^hestia-cockpit$" --format "Container: {{.Names}}  {{.Status}}  {{.Ports}}"
echo "Oberfläche: http://localhost:8090  (Benutzer: admin)"
