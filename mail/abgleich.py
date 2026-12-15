#!/usr/bin/env python3
"""hestia Ordnerabgleich: Welche Postfach-Ordner enthalten dieselben Mails? Es wird nichts verschoben und nichts verändert.

Zwei Ordner gelten als verwandt, wenn viele Mails dieselbe Message-ID tragen. Der Bericht nennt je Paar: nur in A, nur in B, in beiden.
Aufruf:  abgleich.py <Name der gelesenen Kopie> [--min-anteil 0.8] [--max 200]
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))

SQL = """
WITH m AS (
  SELECT konto, ordner, message_id FROM mail.nachricht
  WHERE kopie = %(kopie)s AND message_id IS NOT NULL AND message_id <> ''
  GROUP BY konto, ordner, message_id),
n AS (SELECT konto, ordner, count(*) AS anzahl FROM m GROUP BY konto, ordner),
paar AS (
  SELECT a.konto AS ka, a.ordner AS oa, b.konto AS kb, b.ordner AS ob, count(*) AS beide
  FROM m a JOIN m b ON a.message_id = b.message_id AND (a.konto, a.ordner) < (b.konto, b.ordner)
  GROUP BY 1, 2, 3, 4)
SELECT paar.ka, paar.oa, na.anzahl, paar.kb, paar.ob, nb.anzahl, paar.beide
FROM paar
JOIN n na ON na.konto = paar.ka AND na.ordner = paar.oa
JOIN n nb ON nb.konto = paar.kb AND nb.ordner = paar.ob
WHERE paar.beide::float / LEAST(na.anzahl, nb.anzahl) >= %(anteil)s
ORDER BY paar.beide DESC LIMIT %(max)s
"""

def beziehung(na: int, nb: int, beide: int) -> str:
    if na == nb == beide: return "gleich"
    if beide == na: return "A steckt ganz in B"
    if beide == nb: return "B steckt ganz in A"
    return "überlappend"

def gruppen(paare):
    """Fasst Ordner, die als Kopien voneinander gelten, zu Gruppen zusammen (Vereinigung über die Paare). Rückgabe: Liste von Mengen."""
    eltern = {}
    def wurzel(x):
        while eltern.setdefault(x, x) != x:
            eltern[x] = eltern[eltern[x]]; x = eltern[x]
        return x
    for a, b in paare:
        eltern[wurzel(a)] = wurzel(b)
    teile = {}
    for x in list(eltern): teile.setdefault(wurzel(x), set()).add(x)
    return list(teile.values())

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kopie"); ap.add_argument("--min-anteil", type=float, default=0.8); ap.add_argument("--max", type=int, default=200)
    ap.add_argument("--zusammenfassung", action="store_true", help="nur Anzahl der Paare je Beziehung, ohne Ordnernamen")
    ap.add_argument("--gruppen", action="store_true", help="Ordner zu Kopiergruppen zusammenfassen, nur Zahlen")
    ap.add_argument("--streng", action="store_true", help="bei --gruppen nur Ordner mit genau denselben Mails zusammenfassen")
    a = ap.parse_args(argv)
    import auswerter as A
    con = A.verbinden()
    if a.gruppen:
        paare = [((ka, oa), (kb, ob)) for ka, oa, na, kb, ob, nb, beide in con.execute(SQL, {"kopie": a.kopie, "anteil": a.min_anteil, "max": 10**9})
                 if not a.streng or beziehung(na, nb, beide) == "gleich"]
        g = gruppen(paare)
        ordner_gesamt = con.execute("SELECT count(*) FROM (SELECT DISTINCT konto, ordner FROM mail.nachricht WHERE kopie=%s) x", (a.kopie,)).fetchone()[0]
        ids = con.execute("SELECT count(*), count(DISTINCT message_id) FROM mail.nachricht WHERE kopie=%s AND message_id <> ''", (a.kopie,)).fetchone()
        in_gruppen = sum(len(x) for x in g)
        print(f"Ordner gesamt: {ordner_gesamt}, davon in Kopiergruppen: {in_gruppen}, ohne Gegenstück: {ordner_gesamt - in_gruppen}")
        print(f"Kopiergruppen: {len(g)}, größte Gruppe: {max((len(x) for x in g), default=0)} Ordner")
        for größe, anzahl in sorted({len(x): sum(1 for y in g if len(y) == len(x)) for x in g}.items()): print(f"  Gruppen mit {größe} Ordnern: {anzahl}")
        print(f"Mails mit Message-ID: {ids[0]}, verschiedene Message-IDs: {ids[1]}, Mehrfach-Exemplare: {ids[0] - ids[1]}")
        return
    if a.zusammenfassung:
        summe = {}
        for _, _, na, _, _, nb, beide in con.execute(SQL, {"kopie": a.kopie, "anteil": a.min_anteil, "max": 10**9}):
            summe[beziehung(na, nb, beide)] = summe.get(beziehung(na, nb, beide), 0) + 1
        print(f"Ordnerpaare mit mindestens {a.min_anteil:.0%} gemeinsamen Mails: {sum(summe.values())}")
        for k, v in sorted(summe.items(), key=lambda x: -x[1]): print(f"  {k}: {v}")
        return
    print(f"{'Konto/Ordner A':45} {'nA':>7} | {'Konto/Ordner B':45} {'nB':>7} {'beide':>7}  Beziehung")
    for ka, oa, na, kb, ob, nb, beide in con.execute(SQL, {"kopie": a.kopie, "anteil": a.min_anteil, "max": a.max}):
        print(f"{(ka[:8] + '/' + oa)[:45]:45} {na:>7} | {(kb[:8] + '/' + ob)[:45]:45} {nb:>7} {beide:>7}  {beziehung(na, nb, beide)}")

if __name__ == "__main__":
    main()
