import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kategorien as K

class T(unittest.TestCase):
    def test_regeln_von_hubertus(self):
        for alt, neu in [("Auto Zweck GA", "Auto GA Zweck"), ("BÜ GE Zweck", "Büro GE Zweck"), ("GE Büro Zweck", "Büro GE Zweck"),
                         ("BÜ GA Software", "Büro GA Software"), ("Bür GA Software bruttp", "Büro GA Software brutto"),
                         ("Büro  GA Software brutto", "Büro GA Software brutto"), ("GA Büro Software", "Büro GA Software"),
                         ("priavt GA Restaurant", "Privat GA Restaurant"), ("privat GA Restaurnt hubi", "Privat GA Restaurant hubi"),
                         ("Privat GA Goco", "Privat GA Coco"), ("Prrivat GA Coco ?", "Privat GA Coco ?")]:
            self.assertEqual(K.normiere(alt)[0], neu, alt)
    def test_zuordnung_geht_vor(self):
        self.assertEqual(K.normiere("Versicherung Auto", {"versicherung auto": "Auto GA Versicherung"}), ("Auto GA Versicherung", "zugeordnet", ""))
    def test_unklares_bleibt_stehen(self):
        neu, art, _ = K.normiere("Obi ?"); self.assertEqual((neu, art), ("Obi ?", "klären"))
        self.assertEqual(K.normiere(None), ("", "leer", ""))
    def test_unveraendert(self):
        self.assertEqual(K.normiere("Büro GA Miete")[1], "ok")
        self.assertEqual(K.normiere("privat im Wort")[1], "klären")   # "privat" im Zweck ändert nichts am Bereich-Test

unittest.main() if __name__ == "__main__" else None
