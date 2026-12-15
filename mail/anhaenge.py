#!/usr/bin/env python3
"""hestia Anhang-Prüfung: Bei Mails, die Apple Mail nur teilweise geladen hat (.partial.emlx), liegen die Anhänge getrennt in einem Ordner
"Attachments". Dieses Programm prüft in der Kopie von V10 zweierlei und trägt es in die Datenbank ein:
  anhang_erwartet: Die Mail ist laut Kopfzeile eine Mail mit Anhängen (multipart/mixed).
  anhang_lokal:    Der Ordner mit den Anhängen ist lokal vorhanden.
Das ist wichtig vor dem Löschen beim Provider: Fehlt der Anhang in allen Exemplaren einer Mail, geht er mit dem Löschen verloren.
Aufruf:  anhaenge.py <Kopie von V10> --name 261215-V10
Nur lesend an den Mails. Alles bleibt lokal.
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emlx

def anhang_ordner(wurzel: str, relativ: str) -> str:
    """Der Ordner mit den Anhängen zu .../Messages/<n>.partial.emlx liegt unter .../Attachments/<n>."""
    p = os.path.join(wurzel, relativ)
    return os.path.join(os.path.dirname(os.path.dirname(p)), "Attachments", os.path.basename(p).split(".")[0])

def vorhanden(ordner: str) -> bool:
    try:
        return any(True for _ in os.scandir(ordner))
    except OSError:
        return False

def erwartet(inhaltstyp: str) -> bool:
    """Vorsichtig: Alles außer reinem Text und Text mit Alternativfassung gilt als Mail mit möglichem Anhang (auch eingebettete Bilder)."""
    t = inhaltstyp.strip().lower()
    return not (t == "" or t.startswith("text/") or t.startswith("multipart/alternative"))

RISIKO = ("SELECT count(*) FROM (SELECT message_id FROM mail.nachricht WHERE kopie=%s AND message_id <> '' GROUP BY message_id "
          "HAVING bool_and(coalesce(teilweise AND anhang_erwartet AND NOT anhang_lokal, false))) x")

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("kopie"); ap.add_argument("--name", required=True)
    ap.add_argument("--neu", action="store_true", help="alle Werte dieser Kopie neu berechnen"); a = ap.parse_args(argv)
    wurzel = str(Path(a.kopie).expanduser().resolve())
    import auswerter as A
    con = A.verbinden()
    con.execute("ALTER TABLE mail.nachricht ADD COLUMN IF NOT EXISTS anhang_lokal boolean")
    con.execute("ALTER TABLE mail.nachricht ADD COLUMN IF NOT EXISTS anhang_erwartet boolean"); con.commit()
    if a.neu:
        con.execute("UPDATE mail.nachricht SET anhang_erwartet=NULL, anhang_lokal=NULL WHERE kopie=%s", (a.name,)); con.commit()
    zeilen = con.execute("SELECT id, datei FROM mail.nachricht WHERE kopie=%s AND teilweise AND anhang_erwartet IS NULL", (a.name,)).fetchall()
    print(f"{len(zeilen)} teilweise geladene Mails zu prüfen", flush=True)
    paket = []
    for i, (zeile_id, datei) in enumerate(zeilen, 1):
        try:
            erw = erwartet(emlx.lies_kopf(os.path.join(wurzel, datei))["inhaltstyp"])
        except Exception:
            erw = False
        paket.append((vorhanden(anhang_ordner(wurzel, datei)), erw, zeile_id))
        if len(paket) >= 5000 or i == len(zeilen):
            with con.cursor() as c: c.executemany("UPDATE mail.nachricht SET anhang_lokal=%s, anhang_erwartet=%s WHERE id=%s", paket)
            con.commit(); paket.clear(); print(f"{i} geprüft", flush=True)
    print("Je Konto (erste 8 Zeichen): teilweise geladen | Anhänge laut Kopf erwartet | davon lokal vorhanden | davon fehlend")
    for konto, n, erw, ja, nein in con.execute(
            "SELECT left(konto,8), count(*), count(*) filter (where anhang_erwartet), count(*) filter (where anhang_erwartet and anhang_lokal), "
            "count(*) filter (where anhang_erwartet and not anhang_lokal) FROM mail.nachricht WHERE kopie=%s AND teilweise GROUP BY 1 ORDER BY 2 DESC",
            (a.name,)):
        print(f"  {konto}: {n} | {erw} | {ja} | {nein}")
    print("Verschiedene Mails (nach Message-ID), deren Anhänge in KEINEM Exemplar lokal vorhanden sind:", con.execute(RISIKO, (a.name,)).fetchone()[0])

if __name__ == "__main__":
    main()
