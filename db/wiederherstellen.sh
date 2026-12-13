#!/bin/zsh
# WARNUNG: überschreibt den Inhalt der laufenden hestia-Datenbank mit der Sicherung. Aufruf: wiederherstellen.sh <Datei.sql.gz.enc>
set -e
[[ -f "$1" ]] || { echo "Datei fehlt: $1"; exit 1; }
export HESTIA_SK="$(security find-generic-password -s hestia-sicherung -a hestia -w)"
openssl enc -d -aes-256-cbc -pbkdf2 -pass env:HESTIA_SK -in "$1" | gunzip | docker exec -i hestia-db psql -U hestia -d hestia -v ON_ERROR_STOP=1 -q
echo "Wiederhergestellt aus $1"
