import datetime as dt, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import openpyxl
from openpyxl.styles import Font, PatternFill
import reparatur as R, vergleich as V

KOPF = ["Lfd Nr", "Datum", "Betrag", "Klient", "IBAN", "Art", "Betreff", "Konto"]
def d(t, m=3): return dt.datetime(2025, m, t)
ORIG = [["001", d(1), -10.0, "Rewe", "DE01", "Kartenzahlung", "Einkauf", "CD Büro"],
        ["002", d(2), -20.5, "Shell", "DE02", "Kartenzahlung", "Tanken", "CD Büro"],
        ["003", d(3), 100.0, "Kunde", "DE03", "Überweisung", "Rechnung 5", "PP Büro"],
        ["004", d(4), -7.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro"]]

def mappe(pfad, blatt, zeilen, farbe=False):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = blatt; ws.append(KOPF)
    for z in zeilen: ws.append(z)
    for r in range(2, ws.max_row + 1):
        ws.cell(r, 2).number_format = "dd.mm.yyyy"
        if farbe and ws.cell(r, 8).value == "PP Büro":
            for c in range(1, 9): ws.cell(r, c).font = Font(color="C00000"); ws.cell(r, c).fill = PatternFill("solid", fgColor="FFFFD2")
    wb.save(pfad)

class T(unittest.TestCase):
    def test_reparatur_bewahrt_alles_andere(self):
        with tempfile.TemporaryDirectory() as t:
            o, a, neu, prot = (os.path.join(t, x) for x in ("o.xlsx", "a.xlsx", "n.xlsx", "p.xlsx"))
            mappe(o, "Orig", ORIG)
            aktuell = [ORIG[0][:3] + ["Rewe CD VISA"] + ORIG[0][4:],     # dein Text, bleibt
                       ["002", d(2, 4), -20.5, "Shell", "DE02", "Kartenzahlung", "Tanken", "CD Büro"],   # Datum falsch -> zurück
                       ORIG[2]]                                           # Zeile 004 fehlt -> zurückholen
            mappe(a, "Akt", aktuell, farbe=True)
            R.main(["--original", o, "--original-blatt", "Orig", "--aktuell", a, "--aktuell-blatt", "Akt", "--ausgabe", neu, "--protokoll", prot])
            ws = openpyxl.load_workbook(neu)["Akt"]
            self.assertEqual(ws["B3"].value, d(2))                          # Datum berichtigt
            self.assertEqual(ws["D2"].value, "Rewe CD VISA")                # dein Text bleibt
            self.assertEqual([c.value for c in ws[5]][:8], ["004", d(4), -7.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro"])   # zurückgeholt
            self.assertEqual(ws["B5"].number_format, "dd.mm.yyyy")          # Datumsformat der neuen Zeile
            self.assertEqual(ws["A4"].font.color.rgb, ws["A5"].font.color.rgb)   # Farbe des Kontos „PP Büro“ übernommen
            self.assertEqual(openpyxl.load_workbook(prot).sheetnames, ["Protokoll"])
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
