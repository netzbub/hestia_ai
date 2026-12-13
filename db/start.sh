#!/bin/zsh
# Startet die hestia-Datenbank. Das Passwort liegt im macOS-Schlüsselbund (Eintrag "hestia-db"), nie in Dateien.
set -e
cd "${0:A:h}"
if ! security find-generic-password -s hestia-db -a hestia >/dev/null 2>&1; then
  security add-generic-password -s hestia-db -a hestia -w "$(openssl rand -base64 24 | tr -d '/+=')"
  echo "Passwort neu im Schlüsselbund angelegt (Eintrag hestia-db)."
fi
export HESTIA_DB_PASSWORT="$(security find-generic-password -s hestia-db -a hestia -w)"
docker compose -f compose.yml up -d
docker compose -f compose.yml ps
docker ps --filter name="^hestia-db$" --format "Container: {{.Names}}  {{.Status}}  {{.Ports}}"
