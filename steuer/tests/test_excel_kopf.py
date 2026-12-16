import datetime, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import openpyxl, excel_kopf as E

class T(unittest.TestCase):
    def test_aufbau(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "t.xlsx"); wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Bank"
            ws.append(["Titel der Tabelle"]); ws.append(["Datum", "Betrag", "Verwendungszweck", "Kategorie"])
            ws.append([datetime.datetime(2025, 3, 1), -12.5, "Beispiel Kauf", None]); ws.append([datetime.datetime(2025, 3, 2), 100, "Gehalt", "privat"])
            wb.create_sheet("Leer"); wb.save(p)
            z = E.beschreibe_blatt(openpyxl.load_workbook(p, read_only=True, data_only=True)["Bank"])
            self.assertIn("Kopfzeile in Zeile 2", z[0]); self.assertIn("  Spalte 1: Datum | überwiegend Datum | gefüllt 2 von 2", z)
            self.assertIn("  Spalte 2: Betrag | überwiegend Zahl | gefüllt 2 von 2", z); self.assertIn("  Spalte 4: Kategorie | überwiegend Text | gefüllt 1 von 2", z)
            self.assertNotIn("Beispiel Kauf", " ".join(z))   # Inhalte werden nicht ausgegeben
            self.assertEqual(E.beschreibe_blatt(openpyxl.load_workbook(p, read_only=True)["Leer"]), ["  (leer)"])
unittest.main() if __name__ == "__main__" else None
