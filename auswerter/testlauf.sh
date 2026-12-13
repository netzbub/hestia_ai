#!/bin/zsh
# Echtlauf des Auswerters mit Kontrolle der Datenbank und der Ausgabe.
set -e
B=/Users/hubi/git/austausch/hestia
V="$B/eingang/hestia/- verarbeitet/261213-0615-testlauf.md"
[[ -f "$V" ]] && mv "$V" $B/eingang/hestia/
/opt/homebrew/bin/python3.11 -I "${0:A:h}/auswerter.py"
docker exec hestia-db psql -U hestia -d hestia -c "select freigabe, thema, left(text,70) from wissen.aussage order by 1 desc"
cat $B/ausgabe/hestia/261213-0615-testlauf.md
