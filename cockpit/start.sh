#!/bin/zsh
# Startet das hestia-Cockpit. Das Kennwort des Administrators liegt im macOS-Schlüsselbund (Eintrag "hestia-cockpit").
set -e
cd "${0:A:h}"
if ! security find-generic-password -s hestia-cockpit -a hestia >/dev/null 2>&1; then
  security add-generic-password -s hestia-cockpit -a hestia -w "$(openssl rand -base64 24 | tr -d '/+=')"
  echo "Kennwort neu im Schlüsselbund angelegt (Eintrag hestia-cockpit)."
fi
export HESTIA_COCKPIT_PASSWORT="$(security find-generic-password -s hestia-cockpit -a hestia -w)"
mkdir -p data
[[ -f data/config.yaml ]] || cp config.yaml data/config.yaml
docker compose -f compose.yml up -d
docker ps --filter name="^hestia-cockpit$" --format "Container: {{.Names}}  {{.Status}}  {{.Ports}}"
echo "Oberfläche: http://localhost:8090  (Benutzer: admin, Kennwort: security find-generic-password -s hestia-cockpit -a hestia -w | pbcopy)"
