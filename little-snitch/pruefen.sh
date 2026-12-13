#!/bin/zsh
# Prüft, ob die Little-Snitch-Regelgruppe "Hestia" greift: Alle drei Versuche müssen GESPERRT melden.
t() { if eval "$2" >/dev/null 2>&1; then echo "OFFEN     $1  <- Regel greift nicht"; else echo "GESPERRT  $1"; fi; }
t "Python 3.11" "/opt/homebrew/bin/python3.11 -c \"import urllib.request;urllib.request.urlopen('http://example.com',timeout=6)\""
t "Ollama (Registry)" "ollama pull qwen4:35b-a3b-nvfp4"
t "OrbStack (Container)" "docker run --rm --entrypoint bash pgvector/pgvector:pg17 -c 'timeout 6 bash -c \"exec 3<>/dev/tcp/example.com/80\"'"
echo "--- Lokal muss weiter gehen:"
t "Lokal: Ollama erreichbar (OFFEN ist hier richtig)" "curl -s -m 5 http://127.0.0.1:11434/api/tags"
