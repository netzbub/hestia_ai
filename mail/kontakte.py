#!/usr/bin/env python3
"""hestia Kontakte-Leser: liest dein Adressbuch (Apple Kontakte) lokal und legt Adressen und Namen in die Datenbank.

Gelesen wird die Datenbank der Kontakte-App unter ~/Library/Application Support/AddressBook, nur lesend. Die Adressen dienen als
Liste der geschützten Absender und Empfänger (nichts davon darf als Werbung verschoben werden) und später der festen Sperre.
Aufruf:  kontakte.py [--pruefen]     (--pruefen zählt nur, nichts wird gespeichert)
Alles bleibt lokal. Claude liest weder die Kontakte noch die Ausgabe.
"""
import argparse, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))

WURZEL = Path.home() / "Library/Application Support/AddressBook"
TABELLE = """
CREATE TABLE IF NOT EXISTS wissen.kontakt_adresse (
  adresse      text PRIMARY KEY,     -- kleingeschrieben
  name         text,
  organisation text,
  angelegt     timestamptz NOT NULL DEFAULT now());
"""
SQL = ("SELECT e.ZADDRESS, r.ZFIRSTNAME, r.ZLASTNAME, r.ZORGANIZATION FROM ZABCDEMAILADDRESS e "
       "JOIN ZABCDRECORD r ON e.ZOWNER = r.Z_PK WHERE e.ZADDRESS IS NOT NULL")

def datenbanken(wurzel: Path = WURZEL):
    return sorted(wurzel.rglob("AddressBook-v22.abcddb"))

def kontakte(db: Path):
    """Zeilen (Adresse in Kleinbuchstaben, Name, Organisation). Der Ordner wird schreibgeschützt geöffnet."""
    con = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
    try:
        for adresse, vor, nach, org in con.execute(SQL):
            name = " ".join(x for x in (vor, nach) if x) or None
            yield adresse.strip().lower(), name, org
    finally:
        con.close()

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--pruefen", action="store_true"); a = ap.parse_args(argv)
    dbs = datenbanken()
    if not dbs: sys.exit(f"Keine Kontakte-Datenbank unter {WURZEL} gefunden (Vollzugriff auf die Festplatte nötig?)")
    gesamt = {}
    for db in dbs:
        try:
            for adresse, name, org in kontakte(db):
                gesamt.setdefault(adresse, (name, org))
        except sqlite3.Error as e:
            print(f"{db.parent.name}: nicht lesbar ({e})", file=sys.stderr)
    print(f"{len(dbs)} Datenbank(en), {len(gesamt)} verschiedene Adressen")
    if a.pruefen: return
    import auswerter as A
    con = A.verbinden(); con.execute(TABELLE)
    with con.cursor() as c:
        c.executemany("INSERT INTO wissen.kontakt_adresse (adresse, name, organisation) VALUES (%s,%s,%s) "
                      "ON CONFLICT (adresse) DO UPDATE SET name = EXCLUDED.name, organisation = EXCLUDED.organisation",
                      [(k, v[0], v[1]) for k, v in gesamt.items()])
    con.commit(); print("Gespeichert in wissen.kontakt_adresse")

if __name__ == "__main__":
    main()
