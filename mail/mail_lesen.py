#!/usr/bin/env python3
"""hestia Mail-Leser: liest eine Kopie von ~/Library/Mail/V10 (nie das laufende Mail) und legt den Kopf jeder Mail in die Datenbank.

Gelesen wird nur Message-ID, Datum, Absender, Empfänger, Betreff, Größe, Ordner. Anhänge und Texte bleiben ungelesen.
Aufruf:  mail_lesen.py <Kopie von V10> [--name 261215-Provider] [--pruefen]
         --pruefen zählt nur und zeigt je Konto die Anzahl der Mails, nichts wird gespeichert.
Alles bleibt lokal. Claude liest weder die Mails noch die Ausgabe.
"""
import argparse, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import emlx

TABELLE = """
CREATE SCHEMA IF NOT EXISTS mail;
CREATE TABLE IF NOT EXISTS mail.nachricht (
  id          bigserial PRIMARY KEY,
  kopie       text NOT NULL,           -- Name der gelesenen Kopie
  konto       text NOT NULL,
  ordner      text NOT NULL,
  datei       text NOT NULL,           -- Pfad relativ zur Kopie
  message_id  text,
  datum       timestamptz,
  von         text, an text, cc text, betreff text,
  groesse     bigint,
  teilweise   boolean NOT NULL DEFAULT false,
  UNIQUE (kopie, datei));
CREATE INDEX IF NOT EXISTS nachricht_mid ON mail.nachricht (message_id);
CREATE INDEX IF NOT EXISTS nachricht_ordner ON mail.nachricht (kopie, konto, ordner);
"""

def dateien(wurzel: Path):
    for ordner, _, namen in os.walk(wurzel, followlinks=False):
        for n in namen:
            if n.endswith(".emlx"):
                yield os.path.join(ordner, n)

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kopie"); ap.add_argument("--name"); ap.add_argument("--pruefen", action="store_true")
    a = ap.parse_args(argv)
    wurzel = Path(a.kopie).expanduser().resolve()
    if not wurzel.is_dir(): sys.exit(f"Kein Ordner: {wurzel}")
    name = a.name or wurzel.parent.name
    con = None
    if not a.pruefen:
        import auswerter as A
        con = A.verbinden(); con.execute(TABELLE); con.commit()
    zaehler, start, paket = {}, time.time(), []
    EINFUEGEN = ("INSERT INTO mail.nachricht (kopie,konto,ordner,datei,message_id,datum,von,an,cc,betreff,groesse,teilweise) "
                 "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (kopie, datei) DO NOTHING")
    def speichern():
        if con and paket:
            try:
                with con.cursor() as c: c.executemany(EINFUEGEN, paket)
                con.commit()
            except Exception:   # Ein Datensatz macht das Paket kaputt: einzeln speichern und nur den schlechten überspringen
                con.rollback()
                for zeile in paket:
                    try:
                        with con.cursor() as c: c.execute(EINFUEGEN, zeile)
                        con.commit()
                    except Exception as e:
                        con.rollback(); print(f"nicht gespeichert: {zeile[3]} ({e})", file=sys.stderr)
        paket.clear()
    n = 0
    for pfad in dateien(wurzel):
        rel = os.path.relpath(pfad, wurzel)
        konto, ordner = emlx.ordner_aus_pfad(rel)
        zaehler[konto] = zaehler.get(konto, 0) + 1; n += 1
        if con:
            try:
                k = emlx.lies_kopf(pfad)
            except Exception as e:
                print(f"nicht lesbar: {rel} ({e})", file=sys.stderr); continue
            paket.append((name, konto, ordner, rel, k["message_id"], k["datum"], k["von"], k["an"], k["cc"], k["betreff"], k["groesse"], k["teilweise"]))
            if len(paket) >= 2000: speichern()
        if n % 20000 == 0: print(f"{n} Mails, {time.time() - start:.0f} s", flush=True)
    speichern()
    print(f"Fertig: {n} Mails in {time.time() - start:.0f} s")
    for konto, z in sorted(zaehler.items(), key=lambda x: -x[1]): print(f"  {konto}: {z}")

if __name__ == "__main__":
    main()
