#!/usr/bin/env python3
"""hestia Konten-Zuordnung: ordnet den Konto-Nummern in der Mail-Tabelle die Beschreibung des Kontos aus den Systemkonten zu.
Gelesen wird ~/Library/Accounts/Accounts4.sqlite, nur lesend. Ausgegeben werden nur Nummer (erste 8 Zeichen), Beschreibung, Typ und Mailzahl,
keine Benutzernamen und keine Adressen.
Aufruf:  konten.py <Name der gelesenen Kopie>
"""
import argparse, sqlite3, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))

QUELLE = Path.home() / "Library/Accounts/Accounts4.sqlite"
SQL = ("SELECT a.ZIDENTIFIER, a.ZACCOUNTDESCRIPTION, t.ZACCOUNTTYPEDESCRIPTION FROM ZACCOUNT a LEFT JOIN ZACCOUNTTYPE t ON a.ZACCOUNTTYPE = t.Z_PK")

def beschreibungen(db: Path = QUELLE) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro&immutable=1", uri=True)
    try:
        return {(i or "").upper(): (b or "", t or "") for i, b, t in con.execute(SQL)}
    finally:
        con.close()

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("kopie"); a = ap.parse_args(argv)
    try:
        bekannt = beschreibungen()
    except sqlite3.Error as e:
        print(f"Systemkonten nicht lesbar ({e}), es werden nur Nummern gezeigt", file=sys.stderr); bekannt = {}
    import auswerter as A
    con = A.verbinden()
    print("Nummer   | Beschreibung | Typ | Mails | verschiedene Mails")
    for konto, n, d in con.execute("SELECT konto, count(*), count(DISTINCT message_id) FROM mail.nachricht WHERE kopie=%s GROUP BY konto ORDER BY 2 DESC", (a.kopie,)):
        b, t = bekannt.get(konto.upper(), ("(kein Eintrag: lokal oder entfernt)", ""))
        print(f"{konto[:8]} | {b} | {t} | {n} | {d}")

if __name__ == "__main__":
    main()
