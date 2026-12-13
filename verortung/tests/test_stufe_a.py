import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stufe_a as S

class T(unittest.TestCase):
    def test_inhalt_ohne_navigation(self):
        h = ("<html><body><title>Haus A</title><nav>Suchen</nav><script>x=1</script>"
             "<h1>Haus A</h1><p>Ortsrandlage in Gschwend</p><p>Weitere Services</p><p>Formular</p></body></html>")
        t = S.sichtbarer_text(h)
        self.assertNotIn("x=1", t)
        i = S.inhalt(t)
        self.assertIn("Ortsrandlage", i); self.assertNotIn("Formular", i); self.assertNotIn("Suchen", i)
    def test_endung(self):
        self.assertEqual(S.endung(b"RIFF....WEBP"), ".webp"); self.assertEqual(S.endung(b"\x89PNG\r\n"), ".png")
    def test_dateiname(self):
        self.assertEqual(S.dateiname(3, Path("Haus 196 m² zum Kauf.webarchive")), "03-Haus-196-m-zum-Kauf")

unittest.main() if __name__ == "__main__" else None
