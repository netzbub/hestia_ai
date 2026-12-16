import os, sqlite3, sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import emlx, kontakte, abgleich, anhaenge, konten, wahrheit, baum

MAIL = (b"Message-ID: <ABC@Beispiel.Test>\r\nDate: Tue, 11 Feb 2025 09:30:00 +0100\r\nFrom: Erika Beispiel <erika@example.org>\r\n"
        b"To: Max Muster <max@example.org>\r\nSubject: =?UTF-8?B?QW5mcmFnZSBmw7xyIFBsYW4=?=\r\n\r\nText")

class T(unittest.TestCase):
    def test_emlx_kopf(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "1.emlx"); open(p, "wb").write(str(len(MAIL)).encode() + b"\n" + MAIL + b"\n<?xml version='1.0'?><plist/>")
            k = emlx.lies_kopf(p)
            self.assertEqual(k["message_id"], "abc@beispiel.test"); self.assertEqual(k["betreff"], "Anfrage für Plan")
            self.assertEqual(k["datum"].year, 2025); self.assertFalse(k["teilweise"])
            q = os.path.join(d, "2.partial.emlx"); os.rename(p, q); self.assertTrue(emlx.lies_kopf(q)["teilweise"])
    def test_emlx_defekt_wirft_nicht(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "x.emlx"); open(p, "wb").write(b"kein Mailkopf")
            self.assertEqual(emlx.lies_kopf(p)["message_id"], "")
    def test_kaputte_kopfzeilen(self):
        kaputt = b"Message-ID: <<a>>\r\nCc: <a@b>, <\r\nSubject: =?UTF-8?Q?abc\r\nFrom: x@example.org\r\n\r\nText"
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "k.emlx"); open(p, "wb").write(str(len(kaputt)).encode() + b"\n" + kaputt)
            k = emlx.lies_kopf(p)
            self.assertEqual(k["von"], "x@example.org"); self.assertEqual(k["message_id"], "a")
    def test_nul_zeichen_in_kopfzeile(self):
        roh = b"Message-ID: <a@b>\r\nSubject: Test\x00Ende\r\nFrom: x@example.org\r\n\r\nText"
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "n.emlx"); open(p, "wb").write(str(len(roh)).encode() + b"\n" + roh)
            self.assertNotIn("\x00", emlx.lies_kopf(p)["betreff"])
    def test_ordnerpfad(self):
        self.assertEqual(emlx.ordner_aus_pfad("UUID/Projekte.mbox/250210 Kiba.mbox/ABC/Data/0/1/Messages/5.emlx"), ("UUID", "Projekte/250210 Kiba"))
        self.assertEqual(emlx.ordner_aus_pfad("UUID/INBOX.mbox/ABC/Data/Messages/5.emlx"), ("UUID", "INBOX"))
    def test_kontakte(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "AddressBook-v22.abcddb"; c = sqlite3.connect(db)
            c.executescript("CREATE TABLE ZABCDRECORD (Z_PK INTEGER PRIMARY KEY, ZFIRSTNAME TEXT, ZLASTNAME TEXT, ZORGANIZATION TEXT);"
                            "CREATE TABLE ZABCDEMAILADDRESS (Z_PK INTEGER PRIMARY KEY, ZOWNER INTEGER, ZADDRESS TEXT);"
                            "INSERT INTO ZABCDRECORD VALUES (1,'Erika','Beispiel','Büro X');"
                            "INSERT INTO ZABCDEMAILADDRESS VALUES (1,1,'Erika@Example.org');")
            c.commit(); c.close()
            self.assertEqual(list(kontakte.kontakte(db)), [("erika@example.org", "Erika Beispiel", "Büro X")])
            self.assertEqual(kontakte.datenbanken(Path(d)), [db])
    def test_anhang_erwartet_vorsichtig(self):
        for typ, soll in [("text/plain; charset=utf-8", False), ("multipart/alternative; boundary=x", False), ("multipart/mixed; boundary=x", True),
                          ("multipart/related; boundary=x", True), ("application/pdf", True), ("multipart/signed; protocol=x", True), ("", False)]:
            self.assertEqual(anhaenge.erwartet(typ), soll, typ)
    def test_konten(self):
        with tempfile.TemporaryDirectory() as d:
            db = Path(d) / "Accounts4.sqlite"; c = sqlite3.connect(db)
            c.executescript("CREATE TABLE ZACCOUNTTYPE (Z_PK INTEGER PRIMARY KEY, ZACCOUNTTYPEDESCRIPTION TEXT);"
                            "CREATE TABLE ZACCOUNT (Z_PK INTEGER PRIMARY KEY, ZIDENTIFIER TEXT, ZACCOUNTDESCRIPTION TEXT, ZACCOUNTTYPE INTEGER);"
                            "INSERT INTO ZACCOUNTTYPE VALUES (1,'IMAP');INSERT INTO ZACCOUNT VALUES (1,'abc-123','Provider A',1);")
            c.commit(); c.close()
            self.assertEqual(konten.beschreibungen(db), {"ABC-123": ("Provider A", "IMAP")})
    def test_kategorien(self):
        k = {"erika@example.org"}
        f = lambda von, an, b, o="INBOX": wahrheit.kategorie(von, an, b, o, k)
        self.assertEqual(f("Erika <erika@example.org>", "x@y.de", "Hallo"), "adressbuch")
        self.assertEqual(f("service@paypal.com", "x@y.de", "Zahlung"), "bank_zahlung")
        self.assertEqual(f("noreply@dhl.de", "x@y.de", "Ihr Paket"), "paket_lieferung")
        self.assertEqual(f("shop@beispiel.de", "x@y.de", "Ihre Rechnung Nr. 5"), "rechnung_beleg")
        self.assertEqual(f("a@b.de", "x@y.de", "Plan", "INBOX/PROJEKTE/250210 Test"), "projekt_ordner")
        self.assertEqual(f("a@b.de", "x@y.de", "250210 Plan"), "projekt_nummer")
        self.assertEqual(f("news@shop.de", "x@y.de", "Black Friday Angebot"), "werbung_wahrscheinlich")
        self.assertEqual(f("a@b.de", "x@y.de", "Frage"), "sonstige")
        self.assertEqual(f("erika@example.org", "x@y.de", "Newsletter Angebot"), "adressbuch")   # geschützt vor Werbung
    def test_baum(self):
        z = baum.baum_zeilen({"INBOX": 5, "INBOX/PROJEKTE/A": 3, "INBOX/PROJEKTE/B": 2, "Archiv": 1}, tiefe=3)
        self.assertIn("INBOX  [5 + 5 in Unterordnern]", z); self.assertIn("    PROJEKTE  [0 + 5 in Unterordnern]", z); self.assertIn("        A  [3]", z)
        self.assertEqual(len(baum.baum_zeilen({"a/b/c/d/e": 1}, tiefe=2)), 2)
    def test_gruppen(self):
        g = abgleich.gruppen([(("k", "A"), ("k", "B")), (("k", "B"), ("k", "C")), (("k", "X"), ("k", "Y"))])
        self.assertEqual(sorted(len(x) for x in g), [2, 3])
    def test_anhang_ordner(self):
        self.assertEqual(anhaenge.anhang_ordner("/w", "K/INBOX.mbox/U/Data/3/2/Messages/123.partial.emlx"), "/w/K/INBOX.mbox/U/Data/3/2/Attachments/123")
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(anhaenge.vorhanden(d)); open(os.path.join(d, "x"), "w").close(); self.assertTrue(anhaenge.vorhanden(d))
    def test_beziehung(self):
        self.assertEqual(abgleich.beziehung(5, 5, 5), "gleich"); self.assertEqual(abgleich.beziehung(5, 8, 5), "A steckt ganz in B")
        self.assertEqual(abgleich.beziehung(8, 5, 5), "B steckt ganz in A"); self.assertEqual(abgleich.beziehung(8, 9, 6), "überlappend")

unittest.main() if __name__ == "__main__" else None
