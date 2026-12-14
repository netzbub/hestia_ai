import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import kern as K

class T(unittest.TestCase):
    def test_freigabe_ab_stufe_3(self):
        self.assertFalse(K.braucht_freigabe(1)); self.assertFalse(K.braucht_freigabe(2))
        self.assertTrue(K.braucht_freigabe(3)); self.assertTrue(K.braucht_freigabe(4))
    def test_ordner_nur_in_erlaubten_wurzeln(self):
        with tempfile.TemporaryDirectory() as d:
            erlaubt = Path(d) / "erlaubt"; (erlaubt / "unter").mkdir(parents=True); (Path(d) / "fremd").mkdir()
            K.ERLAUBTE_ORDNER = [erlaubt]
            self.assertIsNotNone(K.ordner_erlaubt(str(erlaubt))); self.assertIsNotNone(K.ordner_erlaubt(str(erlaubt / "unter")))
            self.assertIsNone(K.ordner_erlaubt(str(Path(d) / "fremd")))
            self.assertIsNone(K.ordner_erlaubt(str(erlaubt / ".." / "fremd")))   # Umweg über ..
            (erlaubt / "link").symlink_to(Path(d) / "fremd")
            self.assertIsNone(K.ordner_erlaubt(str(erlaubt / "link")))           # Verknüpfung nach draußen
    def test_faehigkeiten_haben_gleiche_form(self):
        arten = {f["art"] for f in K.faehigkeiten_liste()}
        self.assertEqual(arten, {"stand", "suchen", "freigaben", "verorten"})
        for f in K.faehigkeiten_liste(): self.assertTrue(1 <= f["stufe"] <= 4 and f["text"])

unittest.main() if __name__ == "__main__" else None
