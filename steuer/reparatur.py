#!/usr/bin/env python3
"""hestia Kontenliste reparieren: bessert eine Kontenliste anhand des Imports aus, ohne deine Änderungen rückgängig zu machen.

Aus dem Vergleich (vergleich.py) ergeben sich zwei sichere Reparaturen:
  zurückgeholt   Buchungen, die im Original stehen und im aktuellen Stand fehlen, werden unten angehängt (mit den Farben ihres Kontos).
  korrigiert     Bei Buchungen, deren Datum, Betrag oder IBAN vom Original abweicht, wird dieses Feld auf den Wert des Originals gesetzt.
Nie angefasst werden deine Texte (Klient, Art, Betreff, Kommentare), das Konto, die Kategorie und alles, was neu ist (zum Beispiel remitly).
Die Datei von dir bleibt unverändert, das Ergebnis ist eine neue Datei. Alle Formate, Farben und Zeichnungen bleiben erhalten.
Zusätzlich entsteht ein kurzes Protokoll mit jeder Änderung.

Aufruf:  reparatur.py --original DATEI --original-blatt NAME --aktuell DATEI --aktuell-blatt NAME --ausgabe NEUE.xlsx --protokoll PROTOKOLL.xlsx [--trocken]
"""
import argparse, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import openpyxl
import vergleich as V
from xlsx_aendern import Blatt

SICHER = ("datum", "betrag", "iban")   # nur diese Felder werden auf das Original zurückgesetzt

def plane(funde, neue_konten=()):
    """Aktionen: ('korrigiert', Zeile, Feld, vorher, nachher) und ('zurückgeholt', None, None, None, Originalzeile).
    Zeilen aus Konten, die als neu bekannt sind (zum Beispiel remitly.com), werden nicht als offen gemeldet, sondern nur gezählt."""
    aktionen, offen, neu_gezaehlt = [], [], {}
    neue_konten = {k.lower() for k in neue_konten}
    for art, za, zo, sp, a, c in funde:
        if art == "verschoben?":
            for f in [x for x in sp.split(", ") if x]:
                if f in SICHER: aktionen.append(("korrigiert", za, f, c.get(f), a.get(f)))
                else: offen.append((za, f"{f} unterscheidet sich, nicht geändert"))
        elif art == "fehlt": aktionen.append(("zurückgeholt", None, None, None, a))
        elif art == "unbekannt":
            konto = V.sauber(c.get("konto")).lower()
            if konto in neue_konten: neu_gezaehlt[konto] = neu_gezaehlt.get(konto, 0) + 1
            else: offen.append((za, "Zeile weder im Original noch in der neuen Quelle, nicht geändert"))
    offen += [(None, f"{n} Zeilen im Konto {k} gelten als neu und wurden nicht geändert") for k, n in neu_gezaehlt.items()]
    return aktionen, offen

def wende_an(aktuell: str, blatt: str, spalten: dict, aktionen, ziel: str, akt_rows):
    b = Blatt(aktuell, blatt)
    stile_je_konto = {}
    for r in akt_rows:   # Formate je Konto aus der ersten Zeile dieses Kontos
        k = V.sauber(r.get("konto"))
        if k and k not in stile_je_konto: stile_je_konto[k] = b.stile_von_zeile(r["_zeile"])
    letzte = b.stile_von_zeile(max(r["_zeile"] for r in akt_rows))
    geaendert = set()
    for art, zeile, feld, vorher, nachher in aktionen:
        if art == "korrigiert":
            ref = f"{spalten[feld]}{zeile}"; b.setze(ref, nachher); geaendert.add(ref)
        else:
            werte = {spalten[f]: nachher.get(f) for f in spalten if f in nachher and f != "_zeile"}
            nr = b.zeile_anhaengen(werte, stile_je_konto.get(V.sauber(nachher.get("konto")), letzte))
            geaendert |= {f"{sp}{nr}" for sp in werte}
    b.speichern(ziel)
    return geaendert

def pruefe(alt: str, neu: str, blatt: str, geaendert: set):
    """Alle Zellen müssen gleich sein, außer den geplanten. Rückgabe: Liste unerwarteter Unterschiede."""
    a = openpyxl.load_workbook(alt)[blatt]; n = openpyxl.load_workbook(neu)[blatt]
    fehler = []
    for zeile in n.iter_rows():
        for c in zeile:
            if c.coordinate in geaendert: continue
            if c.row <= a.max_row and a[c.coordinate].value != c.value: fehler.append(c.coordinate)
    return fehler

def protokoll(aktionen, offen, ziel: str):
    sys.path.insert(0, "/Users/hubi/.claude/skills/sk-ex")
    from excel_standard import neue_mappe, kopfzeile, lfd_nr, text, spaltenbreiten, streifen
    wb, ws = neue_mappe("Protokoll")
    kopfzeile(ws, 2, ["lfd Nr", "Aktion", "Zeile", "Feld", "vorher", "nachher"])
    zeilen = []
    for art, zeile, feld, vorher, nachher in aktionen:
        if art == "korrigiert": zeilen.append((art, zeile, feld, V.sauber(vorher), V.sauber(nachher)))
        else: zeilen.append((art, "unten angehängt", "", "", V.anzeige(nachher)))
    zeilen += [("nicht geändert" if z else "Hinweis", z or "", "", "", hinweis) for z, hinweis in offen]
    for i, (a, z, f, v, n) in enumerate(zeilen, 1):
        lfd_nr(ws, 3 + i, i); text(ws, 3 + i, 3, a, fett=True); text(ws, 3 + i, 4, z); text(ws, 3 + i, 5, f); text(ws, 3 + i, 6, v); text(ws, 3 + i, 7, n)
    if zeilen: streifen(ws, f"B4:G{3 + len(zeilen)}")
    spaltenbreiten(ws, {"B": 8, "C": 16, "D": 16, "E": 10, "F": 28, "G": 70})
    wb.save(ziel)

def main(argv=None):
    ap = argparse.ArgumentParser()
    for n in ("original", "aktuell"):
        ap.add_argument(f"--{n}", required=True); ap.add_argument(f"--{n}-blatt", required=True)
    ap.add_argument("--neu"); ap.add_argument("--neu-blatt")
    ap.add_argument("--ausgabe", required=True); ap.add_argument("--protokoll", required=True); ap.add_argument("--trocken", action="store_true")
    ap.add_argument("--neu-umbenennen", nargs="*", default=[], help='Spalte der neuen Quelle unter anderem Namen lesen, zum Beispiel "kom 1=datum"')
    ap.add_argument("--neue-konten", nargs="*", default=[], help="Konten, deren Zeilen neu sind und nicht gemeldet werden, zum Beispiel remitly.com")
    ap.add_argument("--nur-protokoll", action="store_true", help="nur das Protokoll neu schreiben, die Ausgabedatei wird nicht angefasst")
    a = ap.parse_args(argv)
    if os.path.exists(a.ausgabe) and not a.trocken and not a.nur_protokoll: sys.exit(f"Die Datei gibt es schon, nichts überschrieben: {a.ausgabe}")
    ko, orig = V.lade(a.original, a.original_blatt); ka, akt = V.lade(a.aktuell, a.aktuell_blatt)
    neu = V.lade(a.neu, a.neu_blatt, dict(x.split("=", 1) for x in a.neu_umbenennen))[1] if a.neu and a.neu_blatt else []
    funde, _ = V.vergleiche(orig, akt, neu, ko, ka)
    aktionen, offen = plane(funde, a.neue_konten)
    korr = sum(1 for x in aktionen if x[0] == "korrigiert"); zur = sum(1 for x in aktionen if x[0] == "zurückgeholt")
    print(f"Geplant: {korr} Felder korrigieren, {zur} Buchungen zurückholen, {len(offen)} Zeilen bleiben unverändert und stehen im Protokoll")
    if a.trocken: return
    if a.nur_protokoll:
        protokoll(aktionen, offen, a.protokoll); print(f"Protokoll: {a.protokoll}"); return
    spalten = V.spalten_buchstaben(a.aktuell, a.aktuell_blatt)
    geaendert = wende_an(a.aktuell, a.aktuell_blatt, spalten, aktionen, a.ausgabe, akt)
    blattname = V.blatt_waehlen(openpyxl.load_workbook(a.aktuell, read_only=True), a.aktuell_blatt).title
    fehler = pruefe(a.aktuell, a.ausgabe, blattname, geaendert)
    if fehler: sys.exit(f"Kontrolle fehlgeschlagen, unerwartet geänderte Zellen: {fehler[:10]}")
    protokoll(aktionen, offen, a.protokoll)
    print(f"Kontrolle bestanden: {len(geaendert)} Zellen geändert, alle geplant. Neue Datei: {a.ausgabe}\nProtokoll: {a.protokoll}")

if __name__ == "__main__":
    main()
