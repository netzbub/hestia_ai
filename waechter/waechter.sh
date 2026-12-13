#!/bin/zsh
# Wächter: prüft, ob hestia dicht ist. Meldet bei Abweichung per Mitteilung und Protokoll. Löscht und ändert nichts.
LOG="${HESTIA_LOG:-$HOME/Documents/hestia/waechter.log}"; mkdir -p "${LOG:h}"
p=()
for k in FXICloudDriveDocuments FXICloudDriveDesktop; do
  [[ "$(defaults read com.apple.finder $k 2>/dev/null || echo 0)" == 1 ]] && p+=("iCloud-Synchronisierung $k ist wieder an")
done
pgrep -qi "Little Snitch" || p+=("Little Snitch läuft nicht")
aus=$(lsof -nP -iTCP -sTCP:ESTABLISHED 2>/dev/null | awk 'NR>1' | grep -iE '^(python|ollama|orb|com\.docker)' | grep -vE -- '->(127\.0\.0\.1|\[::1\]|localhost)' || true)
[[ -n "$aus" ]] && p+=("Verbindung nach außen: $(echo "$aus" | awk '{print $1" "$9}' | sort -u | head -3 | tr '\n' ';')")
off=$(docker ps --format '{{.Names}} {{.Ports}}' 2>/dev/null | grep -E '^hestia' | grep -E '0\.0\.0\.0|:::' || true)
[[ -n "$off" ]] && p+=("hestia-Container nach außen offen: $off")
if (( ${#p} )); then
  m="${(j:; :)p}"; echo "$(date '+%F %T') WARNUNG $m" >> "$LOG"
  osascript -e "display notification \"$m\" with title \"hestia Wächter\"" 2>/dev/null || true
  exit 1
fi
echo "$(date '+%F %T') ok" >> "$LOG"
