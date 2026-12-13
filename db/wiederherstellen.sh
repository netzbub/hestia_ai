#!/bin/zsh
# WARNUNG: überschreibt den Inhalt der laufenden hestia-Datenbank mit der Sicherung. Aufruf: wiederherstellen.sh <Datei.sql.gz.enc>
set -e
[[ -f "$1" ]] || { echo "Datei fehlt: $1"; exit 1; }
DB=$(docker ps -q --filter ancestor=pgvector/pgvector:pg17 | head -1); [[ -n "$DB" ]] || { echo "hestia-Datenbank läuft nicht (db/start.sh)"; exit 1; }
export HESTIA_SK="$(security find-generic-password -s hestia-sicherung -a hestia -w)"
openssl enc -d -aes-256-cbc -pbkdf2 -pass env:HESTIA_SK -in "$1" | gunzip | docker exec -i "$DB" psql -U hestia -d hestia -v ON_ERROR_STOP=1 -q
echo "Wiederhergestellt aus $1"
