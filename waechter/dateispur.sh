#!/bin/zsh
# Spurensicherung: Läuft, sobald sich eine überwachte CLAUDE.md ändert. Legt eine Kopie ab und protokolliert Zeitpunkt, Dateidaten und laufende Kopier-Programme.
Z="$HOME/Documents/- hestia/hestia/claude-md"; mkdir -p "$Z"; L="$Z/protokoll.log"
for f in /Users/hubi/git/hestia/CLAUDE.md /Users/hubi/.claude/CLAUDE.md; do
  [[ -f "$f" ]] || continue
  n=$(echo "$f" | tr '/' '_'); s=$(shasum -a 256 "$f" | cut -c1-12)
  [[ "$(cat "$Z/.letzter-$n" 2>/dev/null)" == "$s" ]] && continue
  echo "$s" > "$Z/.letzter-$n"; cp -p "$f" "$Z/$(date +%y%m%d-%H%M%S)$n"
  { echo "== $(date '+%F %T') Änderung: $f (sha $s)"
    stat -f "   Größe %z | geändert %Sm | Inode-Änderung %Sc" "$f"
    echo "   Erste Zeile: $(head -1 "$f" | cut -c1-80)"
    echo "   Laufende Kopier-/Skript-Programme:"
    ps -axo pid,ppid,lstart,command | grep -E 'cp |rsync|ditto|mv |python|osascript|Keyboard Maestro|Obsidian|Sync|ccc|node|zsh .*sh' | grep -v -E 'grep|dateispur' | cut -c1-170 | head -15
  } >> "$L"
done
