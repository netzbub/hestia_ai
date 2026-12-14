#!/bin/zsh
# Setzt neuaufsetzen.sh ab Schritt 4 fort: prüft den Speicherort, lädt das Datenbank-Abbild (wiederholt automatisch), startet die Datenbank, sichert, misst Little Snitch.
H=/Users/hubi/git/hestia/git; R=/Users/hubi/git/hestia/orbstack-stand.txt
{
echo "== $(date '+%F %T') Speicherorte"
echo "-- Documents/- hestia/hestia/orbstack:"; ls -la "$HOME/Documents/- hestia/hestia/orbstack" "$HOME/Documents/- hestia/hestia"/orbstack/*/data 2>&1
echo "-- Group Containers (Standard):"; ls -la ~/Library/Group\ Containers/HUAQ24HBR6.dev.orbstack/data 2>&1
echo "-- Docker-Abbilder:"; docker images 2>&1
} > "$R"
if docker image inspect pgvector/pgvector:pg17 >/dev/null 2>&1; then echo "Abbild ist schon da."
else
  echo "Jetzt in Little Snitch die Regelgruppe Hestia abhaken. Ich versuche das Laden alle 5 Sekunden (bis zu 3 Minuten)."
  for i in {1..36}; do
    docker pull pgvector/pgvector:pg17 >/dev/null 2>&1 && { echo "Abbild geladen. Regelgruppe Hestia jetzt wieder anhaken."; break; }
    sleep 5
  done
  docker image inspect pgvector/pgvector:pg17 >/dev/null 2>&1 || { echo "Laden klappt auch ohne Regelgruppe nicht. Bericht: $R"; $H/little-snitch/diagnose.sh; exit 1; }
fi
$H/db/start.sh || exit 1
for i in {1..30}; do docker exec hestia-db pg_isready -U hestia >/dev/null 2>&1 && break; sleep 2; done
$H/db/sichern.sh
$H/little-snitch/diagnose.sh
echo "Fertig. Berichte: $R und /Users/hubi/git/hestia/ls-diagnose.txt"
