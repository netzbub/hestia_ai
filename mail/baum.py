#!/usr/bin/env python3
"""hestia Ordnerbaum: zeigt die Ordnernamen eines Mail-Kontos als Baum mit der Anzahl verschiedener Mails je Ordner (wie tree -d).
Aufruf:  baum.py <Kopie> <Konto-Nummer (Anfang genügt)> [--tiefe 4] [--min 0]
Die Ausgabe enthält deine Ordnernamen. Leite sie in eine Datei um, wenn du sie in Ruhe ansehen willst.
Alles bleibt lokal.
"""
import argparse, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))

def baum_zeilen(zahlen: dict, tiefe: int, minimum: int = 0):
    """zahlen: {Ordnerpfad: Anzahl}. Rückgabe: Zeilen mit Einrückung, je Ordner eigene Mails und Summe der Unterordner."""
    knoten = {}
    for pfad, n in zahlen.items():
        teile = [t for t in pfad.split("/") if t]
        for i in range(1, len(teile) + 1):
            k = tuple(teile[:i]); e = knoten.setdefault(k, [0, 0])
            if i == len(teile): e[0] += n   # eigene Mails dieses Ordners
            else: e[1] += n                 # Mails in tieferen Ordnern
    zeilen = []
    for k in sorted(knoten, key=lambda x: [t.lower() for t in x]):
        if len(k) > tiefe: continue
        eigene, unter = knoten[k]
        if eigene + unter < minimum: continue
        zeilen.append(f"{'    ' * (len(k) - 1)}{k[-1]}  [{eigene}" + (f" + {unter} in Unterordnern" if unter else "") + "]")
    return zeilen

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kopie"); ap.add_argument("konto"); ap.add_argument("--tiefe", type=int, default=4); ap.add_argument("--min", type=int, default=0)
    a = ap.parse_args(argv)
    import auswerter as A
    con = A.verbinden()
    zahlen = {o: n for o, n in con.execute("SELECT ordner, count(DISTINCT message_id) FROM mail.nachricht WHERE kopie=%s AND konto LIKE %s GROUP BY ordner",
                                           (a.kopie, a.konto + "%"))}
    print(f"Konto {a.konto}: {len(zahlen)} Ordner, {sum(zahlen.values())} Mails (je Ordner verschiedene, Mails in mehreren Ordnern mehrfach gezählt)")
    print("\n".join(baum_zeilen(zahlen, a.tiefe, a.min)))

if __name__ == "__main__":
    main()
