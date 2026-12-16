#!/usr/bin/env python3
"""hestia Excel-Kopf: zeigt den Aufbau einer Excel-Datei, ohne Inhalte auszugeben.
Je Tabellenblatt: Größe, die Kopfzeile (Spaltennamen) und je Spalte, ob dort überwiegend Datum, Zahl oder Text steht und wie viele Zellen gefüllt sind.
Aufruf:  excel_kopf.py <Datei.xlsx> [--blatt NAME]
Nur lesend, die Datei wird nie verändert. Alles bleibt lokal.
"""
import argparse, datetime, sys
import openpyxl

PROBE = 300

def art(wert) -> str:
    if wert is None or (isinstance(wert, str) and not wert.strip()): return "leer"
    if isinstance(wert, (datetime.datetime, datetime.date)): return "Datum"
    if isinstance(wert, bool): return "Text"
    if isinstance(wert, (int, float)): return "Zahl"
    return "Text"

def kopfzeile(zeilen):
    """Erste Zeile unter den ersten zehn, die mindestens drei gefüllte Textzellen hat. Rückgabe: (Index, Zellen)."""
    for i, z in enumerate(zeilen[:10]):
        if sum(1 for c in z if isinstance(c, str) and c.strip()) >= 3: return i, z
    return 0, zeilen[0] if zeilen else ()

def beschreibe_blatt(blatt) -> list:
    zeilen = [tuple(z) for z in blatt.iter_rows(values_only=True)]
    zeilen = [z for z in zeilen if any(c is not None for c in z)]
    if not zeilen: return ["  (leer)"]
    i, kopf = kopfzeile(zeilen)
    daten = zeilen[i + 1:]
    ausgabe = [f"  Zeilen mit Inhalt: {len(zeilen)}, Kopfzeile in Zeile {i + 1}, Datenzeilen: {len(daten)}"]
    for s, name in enumerate(kopf):
        werte = [art(z[s]) if s < len(z) else "leer" for z in daten[:PROBE]]
        gefuellt = [w for w in werte if w != "leer"]
        haupt = max(set(gefuellt), key=gefuellt.count) if gefuellt else "leer"
        ausgabe.append(f"  Spalte {s + 1}: {str(name)[:40] if name is not None else '(ohne Name)'} | überwiegend {haupt} | gefüllt {len(gefuellt)} von {len(werte)}")
    return ausgabe

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("datei"); ap.add_argument("--blatt"); a = ap.parse_args(argv)
    wb = openpyxl.load_workbook(a.datei, read_only=True, data_only=True)
    namen = [a.blatt] if a.blatt else wb.sheetnames
    print(f"Tabellenblätter: {', '.join(wb.sheetnames)}")
    for n in namen:
        print(f"\nBlatt „{n}“")
        print("\n".join(beschreibe_blatt(wb[n])))

if __name__ == "__main__":
    main()
