#!/bin/zsh
# Setzt die hestia-Datenbank in OrbStack komplett neu auf, in einem Lauf. Einziger Handgriff dazwischen: Speicherort in den OrbStack-Settings.
H=/Users/hubi/git/hestia/git
echo "1/5 Alte Sicherungen löschen"
rm -v "$HOME/Documents/- hestia/hestia"/sicherung/*-hestia.sql.gz.enc 2>/dev/null || echo "(keine vorhanden)"
echo "2/5 Alten Container, Netze und Volume entfernen"
for p in db hestia; do HESTIA_DB_PASSWORT=x docker compose -p $p -f $H/db/compose.yml down -v 2>&1 | tail -4; done
echo "3/5 Zielordner anlegen"
mkdir -p "$HOME/Documents/- hestia/hestia/orbstack"
echo
echo "HANDGRIFF: OrbStack > Settings > Storage > Location > Other… > Documents/- hestia/hestia/orbstack wählen, dann Apply and Restart."
echo -n "Wenn OrbStack wieder läuft, hier Enter drücken: "; read -r
for i in {1..60}; do docker info >/dev/null 2>&1 && break; sleep 2; done
docker info >/dev/null 2>&1 || { echo "Docker antwortet nicht. Läuft OrbStack?"; exit 1; }
echo "4/5 Speicherort prüfen"
if [[ -z "$(ls -A "$HOME/Documents/- hestia/hestia/orbstack" 2>/dev/null)" ]]; then echo "WARNUNG: Der Ordner ~/Documents/- hestia/hestia/orbstack ist leer, der Speicherort wurde wohl nicht umgestellt."; else du -sh "$HOME/Documents/- hestia/hestia/orbstack"; fi
if ! docker image inspect pgvector/pgvector:pg17 >/dev/null 2>&1; then
  echo "Das Datenbank-Abbild fehlt und muss einmal geladen werden. In Little Snitch die Regelgruppe Hestia kurz abhaken (abschalten)."
  echo -n "Dann hier Enter drücken: "; read -r
  docker pull pgvector/pgvector:pg17 || { echo "Laden fehlgeschlagen."; exit 1; }
  echo "Jetzt die Regelgruppe Hestia in Little Snitch wieder anhaken."
fi
echo "5/5 Datenbank starten und erste Sicherung anlegen"
$H/db/start.sh || exit 1
for i in {1..30}; do docker exec hestia-db pg_isready -U hestia >/dev/null 2>&1 && break; sleep 2; done
$H/db/sichern.sh
echo "Fertig. Kontrolle: docker ps --filter name=hestia-db"
