import datetime as dt, os, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import openpyxl, vergleich as V

KOPF = ["Lfd Nr", "Datum", "Betrag", "Klient", "IBAN", "Art", "Betreff", "Konto"]
def d(t, m=3): return dt.datetime(2025, m, t)

def mappe(pfad, blatt, zeilen):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = blatt; ws.append(KOPF)
    for z in zeilen: ws.append(z)
    wb.save(pfad)

ORIG = [["001", d(1), -10.0, "Rewe", "DE01", "Kartenzahlung", "Einkauf", "CD Büro"],
        ["002", d(2), -20.5, "Shell", "DE02", "Kartenzahlung", "Tanken", "CD Büro"],
        ["003", d(3), 100.0, "Kunde", "DE03", "Überweisung", "Rechnung 5", "CD Büro"],
        ["004", d(4), -7.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro"],
        ["005", d(5), -9.9, "Apotheke", "DE05", "Kartenzahlung", "Medikament", "PP privat"]]

class T(unittest.TestCase):
    def test_fehler_werden_gefunden(self):
        with tempfile.TemporaryDirectory() as t:
            o, a, n = (os.path.join(t, x) for x in ("o.xlsx", "a.xlsx", "n.xlsx"))
            mappe(o, "03 Bank X Imp mod a", ORIG)
            aktuell = [ORIG[0][:3] + ["Rewe CD VISA"] + ORIG[0][4:],               # ergänzter Text: in Ordnung
                       ORIG[1],                                                      # unverändert
                       ORIG[1],                                                      # doppelt
                       ["004", d(4), -70.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro"],   # Betrag verrutscht -> verschoben?
                       ["005", d(5), -9.9, "Fremder Text", "DE05", "Kartenzahlung", "Anderes", "PP privat"],  # Text anders
                       ["900", d(9), -5.0, "Remitly", "DE09", "Überweisung", "Transfer", "PP Büro"]]          # aus neuer Quelle
            mappe(a, "05 Bank X Imp mod c", aktuell)
            mappe(n, "2025-2026 01", [["900", d(9), -5.0, "Remitly", "DE09", "Überweisung", "Transfer", "PP Büro"]])
            ko, orig = V.lade(o, "mod a"); ka, akt = V.lade(a, "mod c"); neu = V.lade(n, "2025")[1]
            funde, z = V.vergleiche(orig, akt, neu, ko, ka)
            arten = sorted(f[0] for f in funde)
            arten = sorted(arten, key=str.lower)
            self.assertEqual(arten, ["doppelt", "fehlt", "Text anders", "verschoben?"])   # Zeile 003 (Kunde) fehlt, 004 verschoben
            self.assertEqual(z["  verschoben?, anders in: betrag"], 1)
            self.assertEqual(z["Zeilen aus der neuen Quelle"], 1); self.assertEqual(z["davon mit ergänztem Text"], 1)
            ziel = os.path.join(t, "bericht.xlsx"); V.bericht(funde, z, ziel)
            self.assertEqual(openpyxl.load_workbook(ziel).sheetnames, ["Zusammenfassung", "Abweichungen"])
            import io, contextlib
            puffer = io.StringIO()
            with contextlib.redirect_stdout(puffer): V.main(["--zeige", ziel])
            self.assertIn("Abweichung fehlt: 1", puffer.getvalue())
    def test_ursachen_zahlen(self):
        with tempfile.TemporaryDirectory() as t:
            o, a = os.path.join(t, "o.xlsx"), os.path.join(t, "a.xlsx")
            mappe(o, "Orig", ORIG[:3] + [["004", dt.datetime(2025, 3, 4), -7.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro"]])
            mappe(a, "Akt", [ORIG[0], ORIG[1], ORIG[2][:3] + ["Rewe"] + ORIG[2][4:],        # Text einer anderen Zeile
                             ["004", dt.datetime(2025, 4, 3), -7.0, "Bahn", "DE04", "Lastschrift", "Ticket", "PP Büro"]])  # Tag und Monat vertauscht
            ko, orig = V.lade(o, "Orig"); ka, akt = V.lade(a, "Akt")
            funde, z = V.vergleiche(orig, akt, (), ko, ka)
            self.assertEqual(z["verschoben?, davon Datum mit vertauschtem Tag und Monat"], 1)
            self.assertEqual(z["Text anders, davon Text aus einer anderen Zeile des Originals"], 1)
    def test_neue_quelle_mit_verschobener_datumsspalte(self):
        with tempfile.TemporaryDirectory() as t:
            o, a, n = (os.path.join(t, x) for x in ("o.xlsx", "a.xlsx", "n.xlsx"))
            mappe(o, "Orig", ORIG[:2])
            mappe(a, "Akt", ORIG[:2] + [["900", d(9), -5.0, "Remitly", "", "Überweisung", "Transfer", "remitly.com"],
                                          ["901", d(10), 8.0, "Remitly", "", "Überweisung", "Transfer", "remitly.com"]])
            wb = openpyxl.Workbook(); ws = wb.active; ws.title = "Neu"
            ws.append(["Lfd Nr", "Kom 1", "Betrag", "Klient"]); ws.append(["1", d(9), -5.0, "Remitly"]); ws.append(["2", d(10), -8.0, "Remitly"]); wb.save(n)   # zweite Zeile: Vorzeichen anders
            ko, orig = V.lade(o, "Orig"); ka, akt = V.lade(a, "Akt"); neu = V.lade(n, "Neu", {"kom 1": "datum"})[1]
            funde, z = V.vergleiche(orig, akt, neu, ko, ka)
            self.assertEqual(z["Zeilen aus der neuen Quelle"], 1); self.assertEqual(z["Zeilen aus der neuen Quelle, Betrag mit anderem Vorzeichen"], 1)
            self.assertEqual(z["Zeilen der neuen Quelle, die im aktuellen Stand fehlen"], 0)
            self.assertEqual([f for f in funde if f[0] == "unbekannt"], [])
    def test_blattnamen_listen_und_meldungen(self):
        import io, contextlib
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "x.xlsx"); mappe(p, "Bank X Imp mod", ORIG)
            wb = openpyxl.load_workbook(p); wb.create_sheet("Bank X Imp mod (2)"); wb.save(p)
            puffer = io.StringIO()
            with contextlib.redirect_stdout(puffer): V.main(["--liste", p])
            self.assertIn("„Bank X Imp mod“: 6 Zeilen, 8 Spalten", puffer.getvalue())
            self.assertEqual(V.blatt_waehlen(openpyxl.load_workbook(p), "Bank X Imp mod").title, "Bank X Imp mod")   # genauer Name gewinnt
            with self.assertRaises(SystemExit) as e: V.blatt_waehlen(openpyxl.load_workbook(p), "mod a")
            self.assertIn("nicht gefunden", str(e.exception))
    def test_blattwahl_mehrdeutig_beendet(self):
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "x.xlsx"); mappe(p, "mod a", ORIG)
            wb = openpyxl.load_workbook(p); wb.create_sheet("mod ab"); wb.save(p)
            with self.assertRaises(SystemExit): V.blatt_waehlen(openpyxl.load_workbook(p), "mod")

unittest.main() if __name__ == "__main__" else None
