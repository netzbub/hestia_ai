#!/bin/zsh
# Aufruf: installieren.sh waechter            (Wächter alle 5 Minuten)
#         installieren.sh auswerter           (Auswerter prüft jede Minute den Eingang, arbeitet nur bei neuen Beiträgen)
#         installieren.sh entfernen <name>
set -e
D="${0:A:h}"; L="$HOME/Library/LaunchAgents"; mkdir -p "$L" "$HOME/Documents/- hestia/hestia"
if [[ "$1" == entfernen ]]; then launchctl bootout "gui/$UID/hestia.$2" 2>/dev/null || true; rm -f "$L/hestia.$2.plist"; echo "entfernt: $2"; exit 0; fi
[[ -f "$D/hestia.$1.plist" ]] || { echo "unbekannt: $1"; exit 1; }
cp "$D/hestia.$1.plist" "$L/"; launchctl bootout "gui/$UID/hestia.$1" 2>/dev/null || true
launchctl bootstrap "gui/$UID" "$L/hestia.$1.plist"; echo "aktiv: hestia.$1"
