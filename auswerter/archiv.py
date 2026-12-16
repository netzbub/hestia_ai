#!/usr/bin/env python3
"""hestia Archivweg: große Textmengen (zum Beispiel Chatexporte) ohne Auswertung durch das große Modell ablegen und durchsuchbar machen.

Jeder Ordner im privaten Briefkasten (Name frei, zum Beispiel 250212-261213-Claude-Chats) unter ~/Documents/- hestia/Exchange/Dateien wird in Abschnitte von etwa 1200 Zeichen geteilt.
Einzelne Dateien gehen dagegen an die Auswertung durch das Sprachmodell (auswerter.py).
Das kleine Embedding-Modell (Ollama, nur 127.0.0.1) macht aus jedem Abschnitt eine Zahlenreihe, die samt Text in der
lokalen Datenbank (pgvector) landet. Programmcode in Chats wird vorher entfernt. Alles bleibt lokal, nichts wird freigegeben.

Ablegen:  archiv.py
Suchen:   archiv.py --frage "Was habe ich zu Little Snitch und Ollama beschlossen?" [--zahl 8]
"""
import argparse, hashlib, json, re, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))   # mit python -I gehört der eigene Ordner nicht zum Suchpfad
import auswerter as A

EMBED_MODELL = "nomic-embed-text"
ABSCHNITT = 1200
PAKET = 32

TABELLE = """
CREATE TABLE IF NOT EXISTS wissen.abschnitt (
  id        bigserial PRIMARY KEY,
  quelle    text NOT NULL,
  nr        int  NOT NULL,
  text      text NOT NULL,
  embedding vector(768) NOT NULL,
  angelegt  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (quelle, nr));
CREATE INDEX IF NOT EXISTS abschnitt_vektor ON wissen.abschnitt USING hnsw (embedding vector_cosine_ops);
"""

CODE = re.compile(r"```.*?```", re.S)

def ohne_code(text: str) -> str:
    """Programmcode-Blöcke (mit drei Backticks) durch einen Platzhalter ersetzen."""
    return CODE.sub("[Code entfernt]", text)

def einbetten(texte, praefix: str):
    body = {"model": EMBED_MODELL, "input": [praefix + t for t in texte]}
    req = urllib.request.Request(A.OLLAMA + "/api/embed", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.loads(r.read())["embeddings"]

def vektor(v) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in v) + "]"

def archiv_einheiten():
    try:
        return sorted(p for p in A.PRIVAT.iterdir() if p.is_dir() and not p.name.startswith(".") and not p.name.startswith("-") and p.name != "verarbeitet")
    except OSError as e:
        print(f"Privater Briefkasten nicht lesbar ({A.PRIVAT}): {e}", file=sys.stderr)
        return []

def ablegen(con):
    con.execute(TABELLE); con.commit()
    n = 0
    for einheit in archiv_einheiten():
        for f in A.einheit_dateien(einheit):
            quelle0 = "privat/" + f.relative_to(A.PRIVAT).as_posix()
            for quelle, text, sha in A.datei_einheiten(f, quelle0):
                sha = hashlib.sha256(("archiv:" + sha).encode()).hexdigest()
                if con.execute("SELECT 1 FROM wissen.eingang WHERE sha256=%s", (sha,)).fetchone():
                    continue
                start = time.time()
                teile = list(A.abschnitte(ohne_code(text), ABSCHNITT))
                with con.transaction():
                    for i in range(0, len(teile), PAKET):
                        paket = teile[i:i + PAKET]
                        for j, (t, v) in enumerate(zip(paket, einbetten(paket, "search_document: ")), i):
                            con.execute("INSERT INTO wissen.abschnitt (quelle, nr, text, embedding) VALUES (%s,%s,%s,%s::vector) "
                                        "ON CONFLICT (quelle, nr) DO NOTHING", (quelle, j, t, vektor(v)))
                    con.execute("INSERT INTO wissen.eingang (datei, sha256) VALUES (%s,%s)", ("archiv:" + quelle, sha))
                con.commit()
                print(f"{quelle}: {len(teile)} Abschnitte in {time.time() - start:.0f} s", flush=True)
                n += 1
        A.ablegen(einheit)
    return n

def suche(con, frage: str, zahl: int):
    """Die Abschnitte mit dem ähnlichsten Sinn zur Frage: Liste aus (Abstand, Quelle, Text)."""
    v = einbetten([frage], "search_query: ")[0]
    return [(abstand, quelle, text) for quelle, text, abstand in con.execute(
            "SELECT quelle, text, embedding <=> %s::vector AS abstand FROM wissen.abschnitt ORDER BY abstand LIMIT %s",
            (vektor(v), zahl))]

def suchen(con, frage: str, zahl: int):
    for abstand, quelle, text in suche(con, frage, zahl):
        print(f"\n[{abstand:.3f}] {quelle}\n{text[:600]}")

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--frage"); ap.add_argument("--zahl", type=int, default=8)
    a = ap.parse_args(argv)
    con = A.verbinden()
    if a.frage: suchen(con, a.frage, a.zahl)
    else: print(f"Fertig, {ablegen(con)} Einheiten abgelegt.")

if __name__ == "__main__":
    main()
