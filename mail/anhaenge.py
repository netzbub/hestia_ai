#!/usr/bin/env python3
"""hestia Anhang-Prüfung: Bei Mails, die Apple Mail nur teilweise geladen hat (.partial.emlx), liegen die Anhänge getrennt in einem Ordner
"Attachments". Dieses Programm prüft in der Kopie von V10, ob sie lokal vorhanden sind, und trägt das Ergebnis in die Datenbank ein.
Das ist wichtig vor dem Löschen beim Provider: Fehlt der Anhang lokal, geht er mit dem Löschen verloren.
Aufruf:  anhaenge.py <Kopie von V10> --name 261215-V10
Nur lesend an den Mails. Alles bleibt lokal.
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))

def anhang_ordner(wurzel: str, relativ: str) -> str:
    """Der Ordner mit den Anhängen zu .../Messages/<n>.partial.emlx liegt unter .../Attachments/<n>."""
    p = os.path.join(wurzel, relativ)
    return os.path.join(os.path.dirname(os.path.dirname(p)), "Attachments", os.path.basename(p).split(".")[0])

def vorhanden(ordner: str) -> bool:
    try:
        return any(True for _ in os.scandir(ordner))
    except OSError:
        return False

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("kopie"); ap.add_argument("--name", required=True); a = ap.parse_args(argv)
    wurzel = str(Path(a.kopie).expanduser().resolve())
    import auswerter as A
    con = A.verbinden()
    con.execute("ALTER TABLE mail.nachricht ADD COLUMN IF NOT EXISTS anhang_lokal boolean"); con.commit()
    zeilen = con.execute("SELECT id, datei FROM mail.nachricht WHERE kopie=%s AND teilweise AND anhang_lokal IS NULL", (a.name,)).fetchall()
    print(f"{len(zeilen)} teilweise geladene Mails zu prüfen", flush=True)
    paket = []
    for i, (zeile_id, datei) in enumerate(zeilen, 1):
        paket.append((vorhanden(anhang_ordner(wurzel, datei)), zeile_id))
        if len(paket) >= 5000 or i == len(zeilen):
            with con.cursor() as c: c.executemany("UPDATE mail.nachricht SET anhang_lokal=%s WHERE id=%s", paket)
            con.commit(); paket.clear(); print(f"{i} geprüft", flush=True)
    print("Je Konto (erste 8 Zeichen): teilweise geladen, davon Anhänge lokal vorhanden, davon nicht vorhanden")
    for konto, n, ja, nein in con.execute(
            "SELECT left(konto,8), count(*), count(*) filter (where anhang_lokal), count(*) filter (where not anhang_lokal) "
            "FROM mail.nachricht WHERE kopie=%s AND teilweise GROUP BY 1 ORDER BY 2 DESC", (a.name,)):
        print(f"  {konto}: {n}, vorhanden {ja}, nicht vorhanden {nein}")

if __name__ == "__main__":
    main()
