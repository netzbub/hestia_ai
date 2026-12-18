#!/usr/bin/env python3
"""hestia Kontenliste vergleichen: findet Fehler, die beim Sortieren, Filtern und Kopieren in Excel entstanden sind.

Verglichen wird der aktuelle Stand mit dem Original direkt nach dem Import. Eine Buchung erkennt das Programm an Datum, Betrag, IBAN und Konto.
Dein Text in Klient, Art und Betreff darf ergänzt sein (zum Beispiel um „CD VISA“), das gilt als in Ordnung. Gemeldet werden:
  fehlt          Buchung steht im Original, aber nicht im aktuellen Stand
  doppelt        Buchung steht öfter im aktuellen Stand als im Original
  unbekannt      Buchung steht im aktuellen Stand, aber weder im Original noch in der neuen Quelle (zum Beispiel Datum und Betrag verrutscht)
  Text anders    Buchung stimmt, aber ein Text ist weder gleich noch eine Ergänzung des Originals (Text einer anderen Zeile?)
  verschoben?    unbekannte Zeile und fehlende Zeile gleichen sich in mindestens zwei Feldern, vermutlich dieselbe Buchung
Nur lesend. Das Ergebnis ist eine neue Excel-Datei, die Originale bleiben unverändert. Alles bleibt lokal.

Blattnamen auflisten:  vergleich.py --liste DATEI [DATEI ...]
Zusammenfassung eines Berichts zeigen:  vergleich.py --zeige BERICHT.xlsx
Aufruf:  vergleich.py --original DATEI --original-blatt NAME --aktuell DATEI --aktuell-blatt NAME [--neu DATEI --neu-blatt NAME] --ausgabe BERICHT.xlsx
Ein Blattname darf abgekürzt sein, wenn er eindeutig ist (zum Beispiel "mod c").
"""
import argparse, datetime, sys
from collections import defaultdict
import openpyxl

BASIS = ["datum", "betrag", "iban", "konto"]
TEXTE = ["klient", "art", "betreff", "kom 1", "kom 2"]

def sauber(x) -> str:
    return " ".join(str(x).split()) if x is not None else ""

def kopf_name(x) -> str:
    return " ".join(str(x).lower().split())

def wert(feld: str, x):
    if feld == "datum":
        if isinstance(x, datetime.datetime): return x.date()
        if isinstance(x, datetime.date): return x
        s = sauber(x)
        for fmt in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"):
            try: return datetime.datetime.strptime(s, fmt).date()
            except ValueError: pass
        return s or None
    if feld == "betrag":
        try: return round(float(str(x).replace(",", ".")) if isinstance(x, str) else float(x), 2)
        except (TypeError, ValueError): return None
    return sauber(x).lower() if x is not None else ""

def blatt_waehlen(wb, name: str):
    if name in wb.sheetnames: return wb[name]
    treffer = [n for n in wb.sheetnames if name.lower() in n.lower()]
    if len(treffer) == 1: return wb[treffer[0]]
    grund = "nicht gefunden" if not treffer else "nicht eindeutig"
    sys.exit(f"Blatt „{name}“ {grund}. Vorhanden: {', '.join(wb.sheetnames)}")

def lade(pfad: str, blatt: str, umbenennen: dict | None = None):
    """Zeilen als Wörterbücher mit normalisierten Spaltennamen; _zeile ist die Zeilennummer in Excel."""
    ws = blatt_waehlen(openpyxl.load_workbook(pfad, data_only=True), blatt)
    zeilen = list(ws.iter_rows())
    k = next((i for i, z in enumerate(zeilen[:10]) if sum(1 for c in z if isinstance(c.value, str) and c.value.strip()) >= 3), 0)
    kopf = {kopf_name(c.value): j for j, c in enumerate(zeilen[k]) if c.value is not None and str(c.value).strip()}
    rows = []
    for z in zeilen[k + 1:]:
        d = {n: z[j].value for n, j in kopf.items() if j < len(z)}
        if all(v is None or sauber(v) == "" for v in d.values()): continue
        for alt, neu_ in (umbenennen or {}).items():   # Spalte unter anderem Namen lesen, zum Beispiel "kom 1" als "datum"
            if alt in d: d[neu_] = d.pop(alt)
        d["_zeile"] = z[0].row
        rows.append(d)
    namen = list(kopf)
    for alt, neu_ in (umbenennen or {}).items():
        if alt in namen: namen[namen.index(alt)] = neu_
    return namen, rows

def spalten_buchstaben(pfad: str, blatt: str) -> dict:
    """Spaltenname (normalisiert) -> Excel-Spaltenbuchstabe, nach derselben Kopfzeilen-Erkennung wie beim Laden."""
    from openpyxl.utils import get_column_letter
    ws = blatt_waehlen(openpyxl.load_workbook(pfad, data_only=True), blatt)
    zeilen = list(ws.iter_rows(max_row=12))
    k = next((i for i, z in enumerate(zeilen[:10]) if sum(1 for c in z if isinstance(c.value, str) and c.value.strip()) >= 3), 0)
    return {kopf_name(c.value): get_column_letter(j + 1) for j, c in enumerate(zeilen[k]) if c.value is not None and str(c.value).strip()}

def schluessel(r: dict, felder) -> tuple:
    return tuple(wert(f, r.get(f)) for f in felder)

def vertraeglich(alt, neu) -> bool:
    a, n = sauber(alt).lower(), sauber(neu).lower()
    return not a or a == n or a in n or n in a

def text_abweichungen(a: dict, c: dict, felder) -> list:
    return [f for f in felder if f in a and f in c and not vertraeglich(a.get(f), c.get(f))]

def vergleiche(orig, akt, neu=(), kopf_o=(), kopf_a=()):
    felder = [f for f in BASIS if f in kopf_o and f in kopf_a]
    if "datum" not in felder or "betrag" not in felder: sys.exit("Spalten Datum und Betrag müssen in beiden Blättern vorkommen.")
    texte = [f for f in TEXTE if f in kopf_o and f in kopf_a]
    alle_texte = {f: {wert(f, r.get(f)) for r in orig} - {""} for f in texte}
    ga, gc = defaultdict(list), defaultdict(list)
    for r in orig: ga[schluessel(r, felder)].append(r)
    for r in akt: gc[schluessel(r, felder)].append(r)
    neue, neue_abs = defaultdict(int), defaultdict(int)
    for r in neu:
        k = (wert("datum", r.get("datum")), wert("betrag", r.get("betrag")))
        neue[k] += 1
        if k[1] is not None: neue_abs[(k[0], abs(k[1]))] += 1
    funde, ok, text_ok_ergaenzt, neu_gefunden = [], 0, 0, 0
    def text_fund(a, c):
        """Texte, die weder gleich noch eine Ergänzung des Originals sind, als Fund festhalten (auch bei verschobenen Zeilen)."""
        abw = text_abweichungen(a, c, texte)
        if abw:
            fremd = [f for f in abw if wert(f, c.get(f)) in alle_texte[f] and wert(f, c.get(f)) != wert(f, a.get(f))]
            funde.append(("Text anders", c["_zeile"], a["_zeile"], ", ".join(abw) + (" [Text aus anderer Zeile des Originals: " + ", ".join(fremd) + "]" if fremd else ""), a, c))
        return bool(abw)
    fehlt, extra = [], []
    for key in set(ga) | set(gc):
        la, lc = ga.get(key, [])[:], gc.get(key, [])[:]
        for c in list(lc):
            if not la: break
            a = max(la, key=lambda x: sum(vertraeglich(x.get(f), c.get(f)) for f in texte))
            la.remove(a); lc.remove(c)
            if not text_fund(a, c):
                ok += 1
                text_ok_ergaenzt += any(sauber(a.get(f)) != sauber(c.get(f)) for f in texte)
        fehlt += la
        for c in lc:
            (funde.append(("doppelt", c["_zeile"], None, "", None, c)) if key in ga else extra.append(c))
    # unbekannte Zeilen: stammen sie aus der neuen Quelle?
    unbekannt, neu_vorzeichen = [], 0
    for c in extra:
        k2 = schluessel(c, ["datum", "betrag"])
        k3 = (k2[0], abs(k2[1])) if k2[1] is not None else None
        if neue.get(k2, 0) > 0:
            neue[k2] -= 1; neue_abs[k3] -= 1; neu_gefunden += 1; funde.append(("neu", c["_zeile"], None, "", None, c))
        elif k3 is not None and neue_abs.get(k3, 0) > 0:
            neue_abs[k3] -= 1; neu_vorzeichen += 1; funde.append(("neu", c["_zeile"], None, "", None, c))
            for kk in [x for x in neue if x[0] == k3[0] and x[1] is not None and abs(x[1]) == k3[1] and neue[x] > 0][:1]: neue[kk] -= 1
        else: unbekannt.append(c)
    # Verschiebungsverdacht: unbekannte und fehlende Zeile gleichen sich in mindestens zwei Feldern
    for c in unbekannt:
        beste, treffer = None, 1
        for a in fehlt:
            gleich = sum(1 for f in felder if wert(f, a.get(f)) == wert(f, c.get(f)) and wert(f, a.get(f)) not in (None, ""))
            if gleich > treffer: beste, treffer = a, gleich
        if beste is not None:
            fehlt.remove(beste)
            anders = [f for f in felder if wert(f, beste.get(f)) != wert(f, c.get(f))]
            funde.append(("verschoben?", c["_zeile"], beste["_zeile"], ", ".join(anders), beste, c))
            text_fund(beste, c)
        else:
            funde.append(("unbekannt", c["_zeile"], None, "", None, c))
    funde += [("fehlt", None, a["_zeile"], "", a, None) for a in fehlt]
    zusammen = {"Zeilen im Original": len(orig), "Zeilen im aktuellen Stand": len(akt), "Buchungen in Ordnung": ok,
                "davon mit ergänztem Text": text_ok_ergaenzt, "Zeilen aus der neuen Quelle": neu_gefunden}
    if neu:
        zusammen["Zeilen aus der neuen Quelle, Betrag mit anderem Vorzeichen"] = neu_vorzeichen
        zusammen["Zeilen der neuen Quelle, die im aktuellen Stand fehlen"] = max(0, sum(v for v in neue.values() if v > 0))
    for art in ("fehlt", "doppelt", "unbekannt", "Text anders", "verschoben?"):
        zusammen["Abweichung " + art] = sum(1 for f in funde if f[0] == art)
    zusammen.update(zusatz_auswertung(funde, akt, neu, felder))
    nach_feld = defaultdict(int)
    for f in funde:
        if f[0] == "verschoben?": nach_feld[f[3] or "(keins)"] += 1
    for feld, n in sorted(nach_feld.items(), key=lambda x: -x[1]):
        zusammen[f"  verschoben?, anders in: {feld}"] = n
    return funde, zusammen

def tag_monat_vertauscht(alt, neu) -> bool:
    return isinstance(alt, datetime.date) and isinstance(neu, datetime.date) and alt.day <= 12 and alt.day != alt.month \
        and datetime.date(alt.year, alt.day, alt.month) == neu

def zusatz_auswertung(funde, akt, neu, felder) -> dict:
    """Zusätzliche Zahlen, die helfen, die Ursache der Abweichungen zu erkennen. Keine Namen, nur Zählungen."""
    z = {}
    verschoben = [f for f in funde if f[0] == "verschoben?"]
    z["verschoben?, davon Datum mit vertauschtem Tag und Monat"] = sum(1 for f in verschoben if tag_monat_vertauscht(wert("datum", f[4].get("datum")), wert("datum", f[5].get("datum"))))
    z["verschoben?, davon Betrag mit umgedrehtem Vorzeichen"] = sum(1 for f in verschoben if wert("betrag", f[4].get("betrag")) is not None
                                                                   and wert("betrag", f[5].get("betrag")) == -wert("betrag", f[4].get("betrag")))
    z["Text anders, davon Text aus einer anderen Zeile des Originals"] = sum(1 for f in funde if f[0] == "Text anders" and "[Text aus anderer Zeile" in f[3])
    z["Text anders, sonst (vermutlich deine eigene Änderung)"] = sum(1 for f in funde if f[0] == "Text anders" and "[Text aus anderer Zeile" not in f[3])
    unbekannt = [f[5] for f in funde if f[0] == "unbekannt"]
    nach_konto = defaultdict(list)
    for r in unbekannt: nach_konto[sauber(r.get("konto")) or "(ohne Konto)"].append(wert("datum", r.get("datum")))
    for konto, daten in sorted(nach_konto.items(), key=lambda x: -len(x[1])):
        d = [x for x in daten if isinstance(x, datetime.date)]
        z[f"unbekannt im Konto „{konto}“"] = f"{len(daten)}" + (f" (Datum {min(d):%d.%m.%Y} bis {max(d):%d.%m.%Y})" if d else "")
    if neu:
        k_dm = {(wert("datum", r.get("datum")), wert("betrag", r.get("betrag"))) for r in akt}
        b_ = {wert("betrag", r.get("betrag")) for r in akt}; d_ = {wert("datum", r.get("datum")) for r in akt}
        z["Neue Quelle: Zeilen"] = len(neu)
        art = lambda rows: f"{sum(1 for r in rows if isinstance(wert('datum', r.get('datum')), datetime.date))} als Datum, " \
                           f"{sum(1 for r in rows if not isinstance(wert('datum', r.get('datum')), datetime.date))} als Text oder leer"
        z["Neue Quelle: Datum"] = art(neu)
        z["Aktueller Stand, Konto remitly.com: Zeilen / Datum"] = f"{sum(1 for r in akt if sauber(r.get('konto')).lower() == 'remitly.com')} / " + \
            art([r for r in akt if sauber(r.get("konto")).lower() == "remitly.com"])
        z["Neue Quelle: gleiches Datum und gleicher Betrag im aktuellen Stand"] = sum(1 for r in neu if (wert("datum", r.get("datum")), wert("betrag", r.get("betrag"))) in k_dm)
        z["Neue Quelle: nur gleicher Betrag"] = sum(1 for r in neu if wert("betrag", r.get("betrag")) in b_ and (wert("datum", r.get("datum")), wert("betrag", r.get("betrag"))) not in k_dm)
        z["Neue Quelle: nur gleiches Datum"] = sum(1 for r in neu if wert("datum", r.get("datum")) in d_ and wert("betrag", r.get("betrag")) not in b_)
    return z

def anzeige(r, felder=("datum", "betrag", "klient", "betreff")):
    if r is None: return ""
    return " | ".join(f"{sauber(r.get(f))[:40]}" for f in felder if f in r)

def bericht(funde, zusammen, ziel: str):
    try:
        sys.path.insert(0, "/Users/hubi/.claude/skills/sk-ex")
        from excel_standard import neue_mappe, kopfzeile, lfd_nr, text, spaltenbreiten, streifen
    except ImportError:
        sys.exit("Der Excel-Standard (sk-ex) fehlt.")
    wb, ws = neue_mappe("Zusammenfassung")
    kopfzeile(ws, 2, ["lfd Nr", "Was", "Anzahl"], rechts=(4,))
    for i, (k, v) in enumerate(zusammen.items(), 1):
        lfd_nr(ws, 3 + i, i); text(ws, 3 + i, 3, k); text(ws, 3 + i, 4, v)
    spaltenbreiten(ws, {"B": 8, "C": 38, "D": 12})
    w2 = wb.create_sheet("Abweichungen"); w2.sheet_view.zoomScale = 160; w2.column_dimensions["A"].width = 2.5; w2.row_dimensions[1].height = 15
    kopfzeile(w2, 2, ["lfd Nr", "Art", "Zeile aktuell", "Zeile Original", "Spalten", "Original (Datum | Betrag | Klient | Betreff)", "Aktuell"])
    reihenfolge = {"fehlt": 0, "doppelt": 1, "verschoben?": 2, "unbekannt": 3, "Text anders": 4}
    funde = [f for f in funde if f[0] != "neu"]   # erkannte Zeilen der neuen Quelle sind keine Abweichung
    for i, (art, za, zo, sp, a, c) in enumerate(sorted(funde, key=lambda f: (reihenfolge[f[0]], f[1] or f[2] or 0)), 1):
        lfd_nr(w2, 3 + i, i); text(w2, 3 + i, 3, art, fett=True); text(w2, 3 + i, 4, za); text(w2, 3 + i, 5, zo)
        text(w2, 3 + i, 6, sp); text(w2, 3 + i, 7, anzeige(a)); text(w2, 3 + i, 8, anzeige(c))
    if funde: streifen(w2, f"B4:H{3 + len(funde)}")
    spaltenbreiten(w2, {"B": 8, "C": 14, "D": 14, "E": 14, "F": 22, "G": 60, "H": 60})
    wb.save(ziel)

def blaetter_auflisten(dateien):
    """Je Datei die Blattnamen mit Zeilen- und Spaltenzahl, damit der richtige Name gewählt werden kann."""
    for pfad in dateien:
        wb = openpyxl.load_workbook(pfad, data_only=True)
        print(pfad.rsplit("/", 1)[-1])
        for ws in wb.worksheets:
            print(f"  „{ws.title}“: {ws.max_row} Zeilen, {ws.max_column} Spalten")

def main(argv=None):
    if argv is None: argv = sys.argv[1:]
    if argv and argv[0] == "--liste":
        return blaetter_auflisten(argv[1:])
    if argv and argv[0] == "--zeige":
        ws = openpyxl.load_workbook(argv[1])["Zusammenfassung"]
        for z in ws.iter_rows(min_row=4, values_only=True):
            if z[2]: print(f"{z[2]}: {z[3]}")
        return
    ap = argparse.ArgumentParser()
    for n in ("original", "aktuell"):
        ap.add_argument(f"--{n}", required=True); ap.add_argument(f"--{n}-blatt", required=True)
    ap.add_argument("--neu"); ap.add_argument("--neu-blatt"); ap.add_argument("--ausgabe", required=True)
    ap.add_argument("--neu-umbenennen", nargs="*", default=[], help='Spalte der neuen Quelle unter anderem Namen lesen, zum Beispiel "kom 1=datum"')
    a = ap.parse_args(argv)
    kopf_o, orig = lade(a.original, a.original_blatt)
    kopf_a, akt = lade(a.aktuell, a.aktuell_blatt)
    neu = lade(a.neu, a.neu_blatt, dict(x.split("=", 1) for x in a.neu_umbenennen))[1] if a.neu and a.neu_blatt else []
    funde, zusammen = vergleiche(orig, akt, neu, kopf_o, kopf_a)
    bericht(funde, zusammen, a.ausgabe)
    for k, v in zusammen.items(): print(f"{k}: {v}")
    print(f"Bericht: {a.ausgabe}")

if __name__ == "__main__":
    main()
