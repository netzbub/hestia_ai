#!/bin/zsh
# Verschlüsselte Sicherung der hestia-Datenbank nach ~/Documents/- hestia/hestia/sicherung/ (unabhängig vom OrbStack-Speicherort).
# Verschlüsselt: Selbst wenn ein Systemschalter Dokumente in die Cloud synchronisiert, liegt dort nur Chiffre.
set -e
ZIEL="${HESTIA_SICHERUNG:-$HOME/Documents/- hestia/hestia/sicherung}"
mkdir -p "$ZIEL"
if ! security find-generic-password -s hestia-sicherung -a hestia >/dev/null 2>&1; then
  security add-generic-password -s hestia-sicherung -a hestia -w "$(openssl rand -base64 32 | tr -d '/+=')"
  echo "Schlüssel im Schlüsselbund angelegt (Eintrag hestia-sicherung). Ohne ihn sind die Sicherungen wertlos: Kopie in 1Password ablegen."
fi
DB=$(docker ps -q --filter name='^hestia-db$' | head -1); [[ -n "$DB" ]] || { echo "hestia-Datenbank läuft nicht (db/start.sh)"; exit 1; }
export HESTIA_SK="$(security find-generic-password -s hestia-sicherung -a hestia -w)"
F="$ZIEL/$(date +%y%m%d-%H%M)-hestia.sql.gz.enc"
docker exec "$DB" pg_dump -U hestia -d hestia --clean --if-exists | gzip | openssl enc -aes-256-cbc -pbkdf2 -salt -pass env:HESTIA_SK -out "$F"
if docker volume inspect openwebui_open-webui >/dev/null 2>&1; then
  W="$ZIEL/$(date +%y%m%d-%H%M)-openwebui.tar.gz.enc"
  docker run --rm --entrypoint tar -v openwebui_open-webui:/d:ro ghcr.io/open-webui/open-webui:main -cz -C /d . \
    | openssl enc -aes-256-cbc -pbkdf2 -salt -pass env:HESTIA_SK -out "$W" && echo "Sicherung: $W" \
    || echo "Open-WebUI-Sicherung fehlgeschlagen"
fi
cat > "$ZIEL/../LIESMICH.txt" <<'X'
hestia: Sicherungen der lokalen Datenbank (verschlüsselt, Endung .sql.gz.enc).
Die Datenbank selbst liegt im OrbStack-Speicher (~/Documents/- hestia/hestia/orbstack, Container hestia-db), nicht in diesem Ordner.
Schlüssel: macOS-Schlüsselbund, Eintrag "hestia-sicherung" (Kopie in 1Password).
Auf neuem Mac: OrbStack installieren, git/db/start.sh ausführen, dann git/db/wiederherstellen.sh <Datei>.
X
echo "Sicherung: $F"
