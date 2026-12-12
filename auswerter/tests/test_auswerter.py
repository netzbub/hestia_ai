import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import auswerter as A

BEITRAG = """Von: testchat · 2026-12-12 10.00 · Projekt: demo
Kategorie: Prozess
Gilt: dauerhaft
Quelle: Chat

Der Server heißt silo und ist über ssh hih erreichbar. Max Mustermann hat die Nummer +49 711 123456.
"""

class T(unittest.TestCase):
    def test_kopf(self):
        k, t = A.kopf_und_text(BEITRAG)
        self.assertEqual(k["Kategorie"], "Prozess"); self.assertTrue(t.startswith("Der Server"))
    def test_sperre(self):
        for s in ["Telefon +49 711 123456", "mail max@example.org", "Host 10.8.0.1", "passwort: abc", "DE89 3704 0044 0532 0130 00"]:
            self.assertTrue(A.gesperrt(s), s)
        self.assertFalse(A.gesperrt("Der Mac holt Aufträge selbst ab."))
    def test_modell_freigabe_wird_ueberstimmt(self):
        r = A.pruefe([{"thema": "x", "text": "Nummer +49 711 123456", "freigabe": True},
                      {"thema": "y", "text": "Zugang über ssh hih", "freigabe": True}])
        self.assertFalse(r[0]["freigabe"]); self.assertTrue(r[1]["freigabe"])

unittest.main() if __name__ == "__main__" else None
