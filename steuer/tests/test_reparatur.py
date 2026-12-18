import datetime as dt, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import openpyxl
from openpyxl.styles import Font, PatternFill
import reparatur as R, vergleich as V

# Spalte A ist wie in der echten Liste leer und bleibt für die Markierungen frei
KOPF = [None, "Lfd Nr", "Datum", "Betrag", "Klient", "IBAN", "Art", "Betreff", "Konto"]
def d(t, m=3): return dt.datetime(2025, m, t)
def z(*w): return [None] + list(w)
ORIG = [z("001", d(1), -10.0, "Rewe", "DE01", "Kartenzahlung", "Einkauf", "CD Büro"),
        z("002", d(2), -20.5, "Shell", "DE02", "Kartenzahlung", "Tanken", "CD Büro"),
        z("003", d(3), 100.0, "Kunde", "DE03", "Überweisung", "Rechnung 5", "PP Büro"),
        z("004", d(4), -7.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro")]

def mappe(pfad, blatt, zeilen, farbe=False):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = blatt; ws.append(KOPF)
    for r in zeilen: ws.append(r)
    for r in range(2, ws.max_row + 1):
        ws.cell(r, 3).number_format = "dd.mm.yyyy"
        if farbe and ws.cell(r, 9).value == "PP Büro":
            for c in range(2, 10): ws.cell(r, c).font = Font(color="C00000")
    wb.save(pfad)

def fuellung(zelle): return zelle.fill.fgColor.rgb

class T(unittest.TestCase):
    def test_reparatur_markiert_und_bewahrt_alles_andere(self):
        with tempfile.TemporaryDirectory() as t:
            o, a, neu, prot = (os.path.join(t, x) for x in ("o.xlsx", "a.xlsx", "n.xlsx", "p.xlsx"))
            mappe(o, "Orig", ORIG)
            aktuell = [z("001", d(1), -10.0, "Rewe CD VISA", "DE01", "Kartenzahlung", "Einkauf", "CD Büro"),      # dein Text: ergänzt, in Ordnung
                       z("002", d(2, 4), -20.5, "Shell", "DE02", "Kartenzahlung", "Tanken", "CD Büro"),         # Datum falsch -> orange
                       z("003", d(3), 100.0, "Eigener Text", "DE03", "Überweisung", "Rechnung 5", "PP Büro"),   # Text geändert -> grün
                       z("900", d(9), 5.0, "Remitly", None, "Überweisung", "Transfer", "remitly.com"),           # neue Quelle -> rot
                       z("901", d(1, 1), 1.0, "Unbekannt", None, "Überweisung", "Rätsel", "PP Büro")]           # unbekannt -> gelb
            mappe(a, "Akt", aktuell, farbe=True)
            nq = os.path.join(t, "q.xlsx"); mappe(nq, "Q", [z("1", d(9), -5.0, "Remitly", None, "Überweisung", "Transfer", "remitly.com")])
            R.main(["--original", o, "--original-blatt", "Orig", "--aktuell", a, "--aktuell-blatt", "Akt", "--neu", nq, "--neu-blatt", "Q",
                    "--ausgabe", neu, "--protokoll", prot, "--neue-konten", "remitly.com"])
            ws = openpyxl.load_workbook(neu)["Akt"]
            self.assertEqual(ws["C3"].value, d(2))                           # Datum berichtigt
            self.assertEqual(ws["E2"].value, "Rewe CD VISA")                 # dein Text bleibt
            self.assertEqual([c.value for c in ws[7]][1:9], ["004", d(4), -7.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro"])   # zurückgeholt
            self.assertEqual(ws["C7"].number_format, "dd.mm.yyyy")           # Datumsformat der neuen Zeile
            self.assertEqual(ws["D4"].font.color.rgb, ws["D7"].font.color.rgb)   # Textfarbe des Kontos übernommen
            # Markierungen in Spalte A
            self.assertEqual((ws["A3"].value, fuellung(ws["A3"])), ("C3", "FFFFA200"))
            self.assertTrue(ws["A4"].value.startswith("Text geändert, Original: klient: »Kunde«")); self.assertEqual(fuellung(ws["A4"]), "FF7BC043")
            self.assertEqual((ws["A5"].value, fuellung(ws["A5"]), fuellung(ws["I5"])), ("Zeile komplett eingefügt", "FFFF0000", "FFFF0000"))
            self.assertTrue(ws["A6"].value.startswith("Prüfen")); self.assertEqual(fuellung(ws["A6"]), "FFFFF44F")
            self.assertEqual((ws["A7"].value, fuellung(ws["A7"]), fuellung(ws["E7"])), ("Zeile hat gefehlt", "FF00B0F0", "FF00B0F0"))
            self.assertEqual(ws["A2"].value, None)                           # unveränderte Zeile bleibt unmarkiert
            self.assertEqual(openpyxl.load_workbook(prot).sheetnames, ["Protokoll"])
    def test_mehrere_marken_in_mehreren_spalten(self):
        k3 = [None, None, None] + KOPF[1:]                      # drei leere Spalten A, B, C vor der Tabelle
        def m3(pfad, blatt, zeilen):
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = blatt; ws.append(k3)
            for r in zeilen: ws.append([None, None] + r)
            wb.save(pfad)
        with tempfile.TemporaryDirectory() as t:
            o, a, neu, prot = (os.path.join(t, x) for x in ("o.xlsx", "a.xlsx", "n.xlsx", "p.xlsx"))
            m3(o, "Orig", ORIG[:1]); m3(a, "Akt", [z("001", d(1, 4), -10.0, "Eigener Text", "DE01", "Kartenzahlung", "Einkauf", "CD Büro")])   # Datum falsch UND Text geändert
            R.main(["--original", o, "--original-blatt", "Orig", "--aktuell", a, "--aktuell-blatt", "Akt", "--ausgabe", neu, "--protokoll", prot,
                    ])                                           # ohne Angabe: Markenspalten werden selbst bestimmt
            ws = openpyxl.load_workbook(neu)["Akt"]
            self.assertEqual((ws["A2"].value, fuellung(ws["A2"])), ("E2", "FFFFA200"))
            self.assertTrue(ws["B2"].value.startswith("Text geändert")); self.assertEqual(fuellung(ws["B2"]), "FF7BC043")
            self.assertIsNone(ws["C2"].value)
    def test_spalten_werden_selbst_eingefuegt(self):
        with tempfile.TemporaryDirectory() as t:
            o, a, neu, prot = (os.path.join(t, x) for x in ("o.xlsx", "a.xlsx", "n.xlsx", "p.xlsx"))
            mappe(o, "Orig", ORIG[:2])
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Akt"; ws.append(KOPF)
            ws.append(z("001", d(1, 4), -10.0, "Eigener Text", "DE01", "Kartenzahlung", "Einkauf", "CD Büro"))   # Datum falsch UND Text geändert
            ws.append(ORIG[1]); ws["K2"] = "=D2*2"; ws["K3"] = "=SUM(D2:D3)"; ws.merge_cells("H3:I3")
            andere = wb.create_sheet("Summe"); andere["A1"] = "='Akt'!D2"
            wb.save(a)
            R.main(["--original", o, "--original-blatt", "Orig", "--aktuell", a, "--aktuell-blatt", "Akt", "--ausgabe", neu, "--protokoll", prot])
            mb = openpyxl.load_workbook(neu); ws = mb["Akt"]
            self.assertEqual((ws["A2"].value, fuellung(ws["A2"])), ("D2", "FFFFA200"))        # Datum steht jetzt in D
            self.assertTrue(ws["B2"].value.startswith("Text geändert")); self.assertEqual(fuellung(ws["B2"]), "FF7BC043")
            self.assertEqual((ws["C1"].value, ws["D1"].value, ws["E3"].value), ("Lfd Nr", "Datum", -20.5))
            self.assertEqual((ws["L2"].value, ws["L3"].value, mb["Summe"]["A1"].value), ("=E2*2", "=SUM(E2:E3)", "='Akt'!E2"))
            self.assertIn("I3:J3", [str(m) for m in ws.merged_cells.ranges])
            self.assertEqual(ws["D2"].value, d(1))                                            # Datum korrigiert
    def test_formel_verschieben(self):
        X = __import__("xlsx_aendern")
        self.assertEqual(X.schiebe_formel('=A1+B2+$C$3+SUM(B:D)+"B2"+LOG10(4)+Andere!B2+\'Akt\'!B2', 2, 1, "Akt", True),
                         '=A1+C2+$D$3+SUM(C:E)+"B2"+LOG10(4)+Andere!B2+\'Akt\'!C2')
    def test_zellbezeichnungen(self):
        self.assertEqual(R.refs_text(23, [6, 13, 14, 15, 16]), "F23; M23 - P23")
        self.assertEqual(R.refs_text(5, [3, 4]), "C5; D5")
        self.assertEqual(R.refs_text(5, [3]), "C5")
    def test_neue_konten_werden_nur_gezaehlt(self):
        funde = [("unbekannt", 5, None, "", None, {"konto": "remitly.com"}), ("unbekannt", 6, None, "", None, {"konto": "PP Büro"})]
        aktionen, offen = R.plane(funde, ["remitly.com"])
        self.assertEqual(aktionen, [])
        self.assertEqual(sorted(o[1] for o in offen), ["1 Zeilen im Konto remitly.com gelten als neu und wurden nicht geändert",
                                                       "Zeile weder im Original noch in der neuen Quelle, nicht geändert"])
    def test_vorhandene_datei_wird_nicht_ueberschrieben(self):
        with tempfile.TemporaryDirectory() as t:
            o, a = os.path.join(t, "o.xlsx"), os.path.join(t, "a.xlsx"); mappe(o, "Orig", ORIG); mappe(a, "Akt", ORIG)
            with self.assertRaises(SystemExit): R.main(["--original", o, "--original-blatt", "Orig", "--aktuell", a, "--aktuell-blatt", "Akt",
                                                        "--ausgabe", a, "--protokoll", os.path.join(t, "p.xlsx")])

unittest.main() if __name__ == "__main__" else None
