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
FARBE = {"zellen": "FFA200", "fehlte": "00B0F0", "neu": "FF0000", "pruefen": "FFF44F", "text": "7BC043"}   # Hintergrund in Spalte A
RANG = ["fehlte", "neu", "zellen", "pruefen", "text"]   # bei mehreren Marken gewinnt die Farbe der ersten

def refs_text(zeile: int, nummern) -> str:
    """Zellbezeichnungen einer Zeile: einzelne mit Semikolon, Folgen ab drei Zellen als Bereich, zum Beispiel "F23; M23 - P23"."""
    from openpyxl.utils import get_column_letter as L
    n = sorted(set(nummern)); teile, i = [], 0
    while i < len(n):
        j = i
        while j + 1 < len(n) and n[j + 1] == n[j] + 1: j += 1
        if j - i >= 2: teile.append(f"{L(n[i])}{zeile} - {L(n[j])}{zeile}")
        else: teile += [f"{L(x)}{zeile}" for x in n[i:j + 1]]
        i = j + 1
    return "; ".join(teile)

def sammle_marken(funde, aktionen, spalten, neue_zeilen, neue_konten):
    """Zeile -> {Art: Text oder Liste}. Arten: zellen, fehlte, neu, pruefen, text."""
    from openpyxl.utils import column_index_from_string as N
    marken = {}
    def m(z): return marken.setdefault(z, {})
    for art, zeile, feld, vorher, nachher in aktionen:
        if art == "korrigiert": m(zeile).setdefault("zellen", []).append(N(spalten[feld]))
    for nr in neue_zeilen: m(nr)["fehlte"] = "Zeile hat gefehlt"
    for art, za, zo, sp, a, c in funde:
        if art == "neu": m(za)["neu"] = "Zeile komplett eingefügt"
        elif art == "unbekannt" and V.sauber(c.get("konto")).lower() not in {k.lower() for k in neue_konten}:
            m(za)["pruefen"] = "Prüfen: weder im Original noch in der neuen Quelle"
        elif art == "unbekannt": m(za)["pruefen"] = "Prüfen: weder im Original noch in der neuen Quelle (Konto " + V.sauber(c.get("konto")) + ")"
        elif art == "Text anders":
            felder = [x for x in sp.split(" [")[0].split(", ") if x]
            m(za)["text"] = "Text geändert, Original: " + "; ".join(f"{f}: »{V.sauber(a.get(f))[:50]}«" for f in felder)
    return marken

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
    """Führt die Aktionen aus. Rückgabe: (Blatt, geänderte Zellen, Nummern der neu angehängten Zeilen). Gespeichert wird erst nach dem Markieren."""
    b = Blatt(aktuell, blatt)
    neue_zeilen = []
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
            neue_zeilen.append(nr); geaendert |= {f"{sp}{nr}" for sp in werte}
    return b, geaendert, neue_zeilen

def marken_texte(zeile: int, m: dict) -> list:
    """Marken einer Zeile in der Rangfolge: Liste aus (Art, Text)."""
    texte = []
    for art in RANG:
        if art == "zellen" and "zellen" in m: texte.append((art, refs_text(zeile, m["zellen"])))
        elif art != "zellen" and art in m: texte.append((art, m[art]))
    return texte

def pruefe_marken_spalten(b: Blatt, marken_spalten, spalten: dict):
    """Die Markenspalten müssen leer sein, sonst würden Daten überschrieben."""
    belegt = []
    for sp in marken_spalten:
        if sp != "A" and sp in spalten.values(): belegt.append(sp)
    if belegt:
        sys.exit("Die Spalten " + ", ".join(belegt) + " enthalten Daten (zum Beispiel eine Überschrift). Füge in Excel zuerst leere Spalten ein "
                 "(Spalte B markieren, Rechtsklick, Zellen einfügen), speichere als neue Fassung und gib diese Datei an.")

def markiere(b: Blatt, marken: dict, letzte_spalte: int, marken_spalten=("A",)) -> set:
    """Marken in die Markenspalten: die erste in Spalte A, weitere in B und C. Bei Zeilen, die gefehlt haben oder neu sind, wird die ganze Zeile gefärbt.
    Jede Marke steht in einer eigenen Spalte mit eigener Farbe; nichts wird zusammengefasst."""
    from openpyxl.utils import get_column_letter as L
    geaendert = set()
    for sp in marken_spalten: b.spaltenbreite(_nr(sp), 26)
    for zeile, m in sorted(marken.items()):
        texte = marken_texte(zeile, m)
        if texte[0][0] in ("fehlte", "neu"):
            for sp in range(1, letzte_spalte + 1): b.fuelle(f"{L(sp)}{zeile}", FARBE[texte[0][0]])
        if len(texte) > len(marken_spalten): sys.exit(f"Zeile {zeile} hat {len(texte)} Marken, aber nur {len(marken_spalten)} Markenspalten.")
        for sp, (art, txt) in zip(marken_spalten, texte):
            b.fuelle(f"{sp}{zeile}", FARBE[art]); b.setze(f"{sp}{zeile}", txt); geaendert.add(f"{sp}{zeile}")
    return geaendert

def _nr(buchstabe: str) -> int:
    from openpyxl.utils import column_index_from_string
    return column_index_from_string(buchstabe)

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
    ap.add_argument("--marken-spalten", nargs="*", default=None, help="Spalten für die Markierungen; ohne Angabe A und so viele weitere wie nötig (B, C)")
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
    spalten = V.spalten_buchstaben(a.aktuell, a.aktuell_blatt)
    vorab = sammle_marken(funde, aktionen, spalten, [], a.neue_konten)
    noetig = max([len(marken_texte(z, m)) for z, m in vorab.items()] + [1])
    from openpyxl.utils import get_column_letter as GL
    if a.marken_spalten is None: a.marken_spalten = [GL(i) for i in range(1, noetig + 1)]
    if len(a.marken_spalten) < noetig: sys.exit(f"Einzelne Zeilen haben {noetig} Marken, angegeben sind nur {len(a.marken_spalten)} Markenspalten.")
    belegt = [sp for sp in a.marken_spalten if sp != "A" and sp in spalten.values()]
    print(f"Markenspalten: {', '.join(a.marken_spalten)} (höchstens {noetig} Marken in einer Zeile)")
    if belegt:
        sys.exit(f"Es werden {noetig} Markenspalten gebraucht ({', '.join(a.marken_spalten)}), aber {', '.join(belegt)} enthält Daten. Füge in Excel im Blatt "
                 f"„{a.aktuell_blatt}“ vor Spalte B {len(belegt)} leere Spalte(n) ein (Spalte B markieren, Rechtsklick, Zellen einfügen), "
                 "speichere als neue Fassung und gib diese Datei als --aktuell an. Es wurde nichts geschrieben.")
    if a.trocken: return
    if a.nur_protokoll:
        protokoll(aktionen, offen, a.protokoll); print(f"Protokoll: {a.protokoll}"); return
    b, geaendert, neue_zeilen = wende_an(a.aktuell, a.aktuell_blatt, spalten, aktionen, a.ausgabe, akt)
    from openpyxl.utils import column_index_from_string as N
    marken = sammle_marken(funde, aktionen, spalten, neue_zeilen, a.neue_konten)
    geaendert |= markiere(b, marken, max(N(x) for x in spalten.values()), a.marken_spalten)
    b.speichern(a.ausgabe)
    blattname = V.blatt_waehlen(openpyxl.load_workbook(a.aktuell, read_only=True), a.aktuell_blatt).title
    fehler = pruefe(a.aktuell, a.ausgabe, blattname, geaendert)
    if fehler: sys.exit(f"Kontrolle fehlgeschlagen, unerwartet geänderte Zellen: {fehler[:10]}")
    protokoll(aktionen, offen, a.protokoll)
    zaehl = {k: sum(1 for m in marken.values() if k in m) for k in RANG}
    print(f"Kontrolle bestanden: {len(geaendert)} Zellen geändert, alle geplant. Marken in {', '.join(a.marken_spalten)}: orange {zaehl['zellen']}, blau {zaehl['fehlte']}, "
          f"rot {zaehl['neu']}, gelb {zaehl['pruefen']}, grün {zaehl['text']}\nNeue Datei: {a.ausgabe}\nProtokoll: {a.protokoll}")

if __name__ == "__main__":
    main()
