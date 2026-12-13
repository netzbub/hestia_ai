#!/bin/zsh
# Misst, welche Programme tatsächlich ins Netz gehen und ob ein Proxy dazwischen sitzt. Schreibt nur eine Berichtsdatei.
O=/Users/hubi/git/hestia/ls-diagnose.txt
{
echo "== $(date '+%F %T')"
echo "== Little Snitch"; pgrep -l -i snitch; systemextensionsctl list 2>&1 | grep -i -E "obdev|adguard|snitch|network" 
echo "== System-Proxy"; scutil --proxy 2>&1 | head -25; echo "Umgebung:"; env | grep -i proxy
echo "== Python: welches Programm verbindet wirklich"
/opt/homebrew/bin/python3.11 - <<'PY'
import os, sys, subprocess, socket, urllib.request
print("sys.executable:", os.path.realpath(sys.executable))
print("laufende Datei (ps):", subprocess.run(["ps","-o","comm=","-p",str(os.getpid())],capture_output=True,text=True).stdout.strip())
def probe(name, f):
    try: f(); print(name, "-> VERBUNDEN")
    except Exception as e: print(name, "-> Fehler:", type(e).__name__, e)
probe("direkter Socket 1.1.1.1:443", lambda: socket.create_connection(("1.1.1.1",443),timeout=6).close())
probe("urllib ohne Proxy", lambda: urllib.request.build_opener(urllib.request.ProxyHandler({})).open("http://example.com",timeout=8))
probe("urllib mit System-Proxy", lambda: urllib.request.urlopen("http://example.com",timeout=8))
PY
echo "== Ollama: Dienst und Verbindungen"
PID=$(launchctl list | awk '/com.ollama.ollama/{print $1}'); echo "launchd-PID: $PID"; ps -o pid,comm,args -p "$PID" 2>&1 | cut -c1-200
pgrep -l -i ollama
lsof -nP -iTCP -sTCP:ESTABLISHED 2>/dev/null | grep -i ollama
echo "== Alle aktiven Verbindungen von python, ollama, OrbStack (nach außen)"
lsof -nP -iTCP -sTCP:ESTABLISHED 2>/dev/null | grep -i -E "^(python|ollama|orb|com\.docker)" | grep -v -E -- '->(127\.0\.0\.1|\[::1\])'
} > "$O" 2>&1
echo "Fertig: $O"
