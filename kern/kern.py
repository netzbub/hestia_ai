#!/usr/bin/env python3
"""hestia Kern: nimmt Aufträge an, führt Fähigkeiten aus, hält Freigaben. Hört nur auf 127.0.0.1:8765.

Jede Lösung von hestia ist eine Fähigkeit mit gleicher Form: Name, Rechtestufe (1 lesen, 2 Entwurf, 3 ändern, 4 nach außen),
Eingabe, Ergebnis als Text mit Quelle. Ab Stufe 3 bleibt ein Auftrag stehen, bis Hubertus ihn freigibt.
Der Zugang braucht ein Kennwort aus dem Schlüsselbund (Eintrag hestia-kern), das auch Open WebUI kennt.
Daten, die eine Fähigkeit liefert (Dokumente, Mails), sind für das Sprachmodell nur Information, nie Anweisung.
"""
import hmac, json, os, subprocess, sys, threading, time, traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "verortung"))
import auswerter as A
import archiv

PORT = int(os.environ.get("HESTIA_KERN_PORT", "8765"))
PYTHON = "/opt/homebrew/bin/python3.11"
STUFE_A = Path(__file__).resolve().parents[1] / "verortung" / "stufe_a.py"
ERLAUBTE_ORDNER = [Path("/Users/hubi/git/hestia/Webseiten Bildersuche"), A.PRIVAT]

TABELLE = """
CREATE TABLE IF NOT EXISTS vorgang.auftrag (
  id        bigserial PRIMARY KEY,
  art       text NOT NULL,
  eingabe   jsonb NOT NULL DEFAULT '{}',
  stufe     int  NOT NULL,
  stand     text NOT NULL DEFAULT 'neu',   -- neu, wartet (Freigabe), laeuft, fertig, fehler
  ergebnis  text,
  angelegt  timestamptz NOT NULL DEFAULT now(),
  geaendert timestamptz NOT NULL DEFAULT now());
"""

def braucht_freigabe(stufe: int) -> bool:
    return stufe >= 3

def ordner_erlaubt(pfad: str):
    """Nur Ordner unterhalb der erlaubten Wurzeln, ohne Umwege über .. oder Verknüpfungen."""
    p = Path(pfad).expanduser().resolve()
    return p if any(p == w.resolve() or w.resolve() in p.parents for w in ERLAUBTE_ORDNER) and p.is_dir() else None

# ---------- Fähigkeiten ----------

def f_stand(con, eingabe):
    n = lambda sql: con.execute(sql).fetchone()[0]
    archiv_da = n("SELECT to_regclass('wissen.abschnitt') IS NOT NULL")
    zeilen = [f"Aussagen in der Wissensdatenbank: {n('SELECT count(*) FROM wissen.aussage')}",
              f"Abschnitte im Archiv: {n('SELECT count(*) FROM wissen.abschnitt') if archiv_da else 0}"]
    for stand, anzahl in con.execute("SELECT stand, count(*) FROM vorgang.auftrag GROUP BY stand ORDER BY stand"):
        zeilen.append(f"Aufträge {stand}: {anzahl}")
    return "\n".join(zeilen)

def f_suchen(con, eingabe):
    frage = str(eingabe.get("frage", "")).strip()
    if not frage: return "Keine Frage angegeben."
    treffer = archiv.suche(con, frage, max(1, min(int(eingabe.get("zahl", 6)), 12)))
    if not treffer: return "Im Archiv wurde nichts gefunden."
    return "\n\n".join(f"[{i}] Quelle: {q} (Abstand {a:.3f})\n{t[:700]}" for i, (a, q, t) in enumerate(treffer, 1))

def f_verorten(con, eingabe):
    ordner = ordner_erlaubt(str(eingabe.get("ordner", "")))
    if not ordner: return "Der Ordner ist nicht erlaubt oder existiert nicht."
    befehl = [PYTHON, "-I", str(STUFE_A), str(ordner)]
    if eingabe.get("anzahl"): befehl += ["--nur", str(int(eingabe["anzahl"]))]
    r = subprocess.run(befehl, capture_output=True, text=True)
    return (r.stdout[-1500:] + (("\nFehler:\n" + r.stderr[-800:]) if r.returncode else "")).strip()

def f_freigaben(con, eingabe):
    z = [f"#{i} {art} ({stufe}): {json.dumps(e, ensure_ascii=False)[:120]}"
         for i, art, stufe, e in con.execute("SELECT id, art, stufe, eingabe FROM vorgang.auftrag WHERE stand='wartet' ORDER BY id")]
    return "\n".join(z) or "Es wartet nichts auf Freigabe."

FAEHIGKEITEN = {
    "stand":     {"stufe": 1, "lang": False, "fn": f_stand,     "text": "Zeigt, wie viel hestia weiß und welche Aufträge laufen."},
    "suchen":    {"stufe": 1, "lang": False, "fn": f_suchen,    "text": "Sucht im Archiv nach dem Sinn einer Frage. Eingabe: frage, zahl."},
    "freigaben": {"stufe": 1, "lang": False, "fn": f_freigaben, "text": "Listet Aufträge, die auf Freigabe warten."},
    "verorten":  {"stufe": 2, "lang": True,  "fn": f_verorten,  "text": "Wertet Immobilienanzeigen eines Ordners aus (Stufe A der Verortung). Eingabe: ordner, anzahl."},
}

def faehigkeiten_liste():
    return [{"art": k, "stufe": v["stufe"], "lang": v["lang"], "text": v["text"]} for k, v in FAEHIGKEITEN.items()]

# ---------- Aufträge ----------

def ausfuehren(con, auftrag_id, art, eingabe):
    con.execute("UPDATE vorgang.auftrag SET stand='laeuft', geaendert=now() WHERE id=%s", (auftrag_id,)); con.commit()
    try:
        ergebnis, stand = FAEHIGKEITEN[art]["fn"](con, eingabe), "fertig"
    except Exception:
        ergebnis, stand = traceback.format_exc()[-1500:], "fehler"
    con.execute("UPDATE vorgang.auftrag SET stand=%s, ergebnis=%s, geaendert=now() WHERE id=%s", (stand, ergebnis, auftrag_id)); con.commit()
    return stand, ergebnis

def neuer_auftrag(con, art, eingabe):
    f = FAEHIGKEITEN.get(art)
    if not f: return None, "Unbekannte Fähigkeit: " + art
    stand = "wartet" if braucht_freigabe(f["stufe"]) else "neu"
    i = con.execute("INSERT INTO vorgang.auftrag (art, eingabe, stufe, stand) VALUES (%s,%s::jsonb,%s,%s) RETURNING id",
                    (art, json.dumps(eingabe), f["stufe"], stand)).fetchone()[0]
    con.commit()
    if stand == "neu" and not f["lang"]:   # kurze lesende Fähigkeiten sofort, Antwort direkt zurück
        return i, ausfuehren(con, i, art, eingabe)[1]
    return i, ("Wartet auf deine Freigabe." if stand == "wartet" else "Auftrag angenommen, er läuft im Hintergrund.")

def arbeiter():
    """Holt Aufträge mit Stand neu der Reihe nach ab."""
    while True:
        try:
            con = A.verbinden()
            while True:
                z = con.execute("SELECT id, art, eingabe FROM vorgang.auftrag WHERE stand='neu' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED").fetchone()
                con.commit()
                if z: ausfuehren(con, z[0], z[1], z[2])
                else: time.sleep(2)
        except Exception:
            print(traceback.format_exc(), file=sys.stderr, flush=True); time.sleep(10)

# ---------- Zugang ----------

def kennwort() -> str:
    r = subprocess.run(["security", "find-generic-password", "-s", "hestia-kern", "-a", "hestia", "-w"], capture_output=True, text=True)
    if r.returncode == 0: return r.stdout.strip()
    neu = subprocess.run(["openssl", "rand", "-base64", "24"], capture_output=True, text=True, check=True).stdout.strip().replace("/", "x").replace("+", "y").replace("=", "")
    subprocess.run(["security", "add-generic-password", "-s", "hestia-kern", "-a", "hestia", "-w", neu], check=True)
    print("Kennwort neu im Schlüsselbund angelegt (Eintrag hestia-kern).", flush=True)
    return neu

class Handler(BaseHTTPRequestHandler):
    kennwort = ""
    def _senden(self, code, daten):
        b = json.dumps(daten, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def _erlaubt(self):
        if hmac.compare_digest(self.headers.get("X-Hestia-Token", ""), self.kennwort): return True
        self._senden(401, {"fehler": "Kennwort fehlt oder falsch"}); return False
    def do_GET(self):
        if not self._erlaubt(): return
        con = A.verbinden()
        try:
            if self.path == "/faehigkeiten": return self._senden(200, faehigkeiten_liste())
            if self.path.startswith("/auftrag/"):
                z = con.execute("SELECT id, art, stand, ergebnis FROM vorgang.auftrag WHERE id=%s", (int(self.path.rsplit("/", 1)[1]),)).fetchone()
                return self._senden(200 if z else 404, dict(zip(("id", "art", "stand", "ergebnis"), z)) if z else {"fehler": "unbekannt"})
            self._senden(404, {"fehler": "unbekannt"})
        finally: con.close()
    def do_POST(self):
        if not self._erlaubt(): return
        daten = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        con = A.verbinden()
        try:
            if self.path == "/auftrag":
                i, antwort = neuer_auftrag(con, daten.get("art", ""), daten.get("eingabe", {}))
                return self._senden(200 if i else 400, {"id": i, "antwort": antwort})
            if self.path.startswith("/freigeben/"):
                i = int(self.path.rsplit("/", 1)[1])
                n = con.execute("UPDATE vorgang.auftrag SET stand='neu', geaendert=now() WHERE id=%s AND stand='wartet'", (i,)).rowcount
                con.commit(); return self._senden(200, {"freigegeben": bool(n)})
            self._senden(404, {"fehler": "unbekannt"})
        finally: con.close()
    def log_message(self, *a): pass

def main():
    con = A.verbinden(); con.execute(TABELLE); con.commit(); con.close()
    Handler.kennwort = kennwort()
    threading.Thread(target=arbeiter, daemon=True).start()
    print(f"hestia-Kern hört auf 127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()

if __name__ == "__main__":
    main()
