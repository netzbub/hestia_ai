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

    def test_abschnitte(self):
        text = "\n\n".join(["a" * 40] * 10)
        teile = list(A.abschnitte(text, 100))
        self.assertTrue(all(len(t) <= 100 for t in teile)); self.assertEqual(sum(t.count("a") for t in teile), 400)
        self.assertEqual(len(list(A.abschnitte("b" * 250, 100))), 3)
    def test_privat_nie_freigegeben(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            A.PRIVAT = Path(d); (Path(d) / "a.md").write_text("Frei erfundener Text ohne Daten.", encoding="utf-8")
            (Path(d) / "b.docx").write_text("ignoriert", encoding="utf-8")
            A.frage_modell = lambda t: [{"thema": "x", "text": "Regel", "freigabe": True}]
            (Path(d) / "Chats").mkdir(); (Path(d) / "Chats" / "x.json").write_text("[]", encoding="utf-8")
            self.assertEqual([p.name for p in A.privat_einheiten()], ["a.md"])   # Ordner gehen den Archivweg
            import archiv; archiv.A.PRIVAT = Path(d)
            self.assertEqual([p.name for p in archiv.archiv_einheiten()], ["Chats"])
            self.assertEqual([p.name for p in A.einheit_dateien(Path(d) / "Chats")], ["x.json"])
            A.ablegen(Path(d) / "a.md")
            self.assertTrue((Path(d) / "- verarbeitet" / "a.md").exists())
    def test_json_export_je_chat(self):
        import tempfile, json
        chats = [{"name": f"Chat {i}", "chat_messages": [{"sender": "human", "text": "x" * 100}]} for i in range(3)]
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "export.json"; f.write_text(json.dumps(chats), encoding="utf-8")
            teile = list(A.datei_einheiten(f, "privat/export.json"))
            self.assertEqual(len(teile), 3); self.assertTrue(teile[1][0].startswith("privat/export.json#2 Chat 1"))
            self.assertEqual(len({t[2] for t in teile}), 3)   # jeder Chat hat seine eigene Prüfsumme
    def test_archiv_ohne_code(self):
        import archiv
        t = "Frage\n```python\nprint(1)\n```\nAntwort"
        self.assertEqual(archiv.ohne_code(t), "Frage\n[Code entfernt]\nAntwort")
        self.assertEqual(archiv.vektor([0.5, 1]), "[0.500000,1.000000]")
    def test_json_chats(self):
        daten = [{"name": "Testchat", "chat_messages": [{"sender": "human", "text": "Frage?"},
                                                         {"sender": "assistant", "text": "Antwort."}]}]
        t = A.json_text(daten)
        self.assertIn("## Testchat", t); self.assertIn("human: Frage?", t); self.assertIn("assistant: Antwort.", t)

unittest.main() if __name__ == "__main__" else None
