#!/usr/bin/env python3
"""hestia Wahrheit-Abgleich: Welche Mails gibt es nur in Kopien, aber nirgends im Wahrheits-Konto (zum Beispiel dem Provider)?
Diese Mails hat Hubertus entweder bewusst gelöscht (Werbung) oder in der Wahrheit anders einsortiert. Das Programm zählt sie und ordnet sie nach
einfachen Regeln den Gruppen zu, die nie als Werbung behandelt werden dürfen. Es verschiebt und löscht nichts.
Aufruf:  wahrheit.py <Kopie> <Konto-Nummer der Wahrheit (Anfang genügt)> [--liste KATEGORIE] [--zahl 40]
Alles bleibt lokal. Die Zählung enthält keine Namen, die Liste (--liste) zeigt Absender und Betreff nur in deinem Terminal.
"""
import argparse, re, sys
from email.utils import getaddresses
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "auswerter"))

BANK_ZAHLUNG = ("comdirect", "bw-bank", "bwbank", "paypal", "remitly", "wise.com", "transferwise", "sparkasse", "volksbank", "commerzbank", "n26", "klarna")
PAKET = ("dhl", "dpd", "hermes", "ups.com", "gls-", "fedex", "deutschepost", "postnord", "packstation", "paketankuendigung")
BEHOERDE = ("finanzamt", "bund.de", "bundesagentur", "rentenversicherung", "krankenkasse", "versicherung", "landratsamt", "stadt-", "gemeinde", "amt-",
            "architektenkammer", "ihk", "zoll", "elster", "allianz", "huk", "axa")
BELEG = ("rechnung", "beleg", "quittung", "kaufbestätigung", "kaufbestaetigung", "bestellbestätigung", "bestellbestaetigung", "zahlungsbestätigung",
         "zahlungsbestaetigung", "invoice", "order confirmation", "bestellung", "lieferschein", "gutschrift", "mahnung")
PAKET_WORTE = ("sendung", "paket", "zustellung", "lieferung", "versandbestätigung", "versandbestaetigung")
WERBUNG = ("newsletter", "angebot", "rabatt", "sale", "black friday", "gutschein", "deal", "% ", "jetzt sichern", "nur heute", "aktion", "mehr erfahren",
           "abmelden", "unsubscribe", "webinar")

def adressen(*felder) -> set:
    return {a.strip().lower() for _, a in getaddresses([f for f in felder if f]) if a}

def kategorie(von: str, an: str, betreff: str, ordner: str, kontakte: set) -> str:
    """Erste zutreffende Gruppe gewinnt. Geschützte Gruppen stehen vor Werbung, damit nichts Wichtiges als Werbung gilt."""
    alle = adressen(von, an)
    absender = adressen(von)
    dom = " ".join(a.split("@")[-1] for a in absender)
    b = (betreff or "").lower()
    if alle & kontakte: return "adressbuch"
    if any(k in dom for k in BANK_ZAHLUNG): return "bank_zahlung"
    if any(k in dom for k in PAKET) or (any(w in b for w in PAKET_WORTE) and any(k in " ".join(absender) for k in ("noreply", "no-reply", "info", "service"))): return "paket_lieferung"
    if any(w in b for w in BELEG): return "rechnung_beleg"
    if any(k in dom for k in BEHOERDE): return "behoerde_versicherung"
    if "projekte" in (ordner or "").lower() and "ueberholt" not in (ordner or "").lower() and "überholt" not in (ordner or "").lower(): return "projekt_ordner"
    if re.search(r"\b\d{6}\b", b): return "projekt_nummer"
    if any(w in b for w in WERBUNG) or any(k in " ".join(absender) for k in ("newsletter", "marketing", "news@", "mailing")): return "werbung_wahrscheinlich"
    return "sonstige"

SQL = """
SELECT n.message_id, min(left(n.konto, 8)), count(DISTINCT n.konto), min(n.von), min(n.an), min(n.betreff), min(n.ordner), min(n.datum)
FROM mail.nachricht n
WHERE n.kopie = %(kopie)s AND n.message_id <> ''
  AND NOT EXISTS (SELECT 1 FROM mail.nachricht w WHERE w.kopie = n.kopie AND w.konto LIKE %(wahr)s AND w.message_id = n.message_id)
GROUP BY n.message_id
"""

SQL_POSTEINGANG = """
SELECT n.message_id, min(left(n.konto, 8)), 1, min(n.von), min(n.an), min(n.betreff), min(n.ordner), min(n.datum)
FROM mail.nachricht n
WHERE n.kopie = %(kopie)s AND n.konto LIKE %(wahr)s AND n.ordner = 'INBOX' AND n.message_id <> ''
  AND NOT EXISTS (SELECT 1 FROM mail.nachricht o WHERE o.kopie = n.kopie AND o.konto = n.konto AND o.ordner <> 'INBOX' AND o.message_id = n.message_id)
GROUP BY n.message_id
"""

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("kopie"); ap.add_argument("wahrheit"); ap.add_argument("--liste"); ap.add_argument("--zahl", type=int, default=40)
    ap.add_argument("--posteingang", action="store_true", help="statt der Mails nur in Kopien: die Mails im Posteingang des Kontos, die in keinem Unterordner stehen")
    a = ap.parse_args(argv)
    import auswerter as A
    con = A.verbinden()
    kontakte = {r[0] for r in con.execute("SELECT adresse FROM wissen.kontakt_adresse")}
    wahr = a.wahrheit + "%"
    in_wahrheit = con.execute("SELECT count(DISTINCT message_id) FROM mail.nachricht WHERE kopie=%s AND konto LIKE %s AND message_id <> ''", (a.kopie, wahr)).fetchone()[0]
    zaehler, proben, je_absender = {}, [], {}
    for mid, konto, nkonten, von, an, betreff, ordner, datum in con.execute(SQL_POSTEINGANG if a.posteingang else SQL, {"kopie": a.kopie, "wahr": wahr}):
        k = kategorie(von or "", an or "", betreff or "", ordner or "", kontakte)
        zaehler[k] = zaehler.get(k, 0) + 1
        if a.liste == k and len(proben) < a.zahl:
            absender = next(iter(sorted(adressen(von))), "")
            if je_absender.get(absender, 0) < 5:   # von demselben Absender höchstens fünf Beispiele
                je_absender[absender] = je_absender.get(absender, 0) + 1
                proben.append((datum, von, betreff, ordner))
    gesamt = sum(zaehler.values())
    print(f"Verschiedene Mails im Wahrheits-Konto: {in_wahrheit}; Adressen im Adressbuch: {len(kontakte)}")
    print(("Mails im Posteingang, die in keinem Unterordner stehen: " if a.posteingang else "Mails, die es nur in Kopien gibt (nicht in der Wahrheit): ") + str(gesamt))
    for k, v in sorted(zaehler.items(), key=lambda x: -x[1]): print(f"  {k}: {v} ({v / max(gesamt, 1):.0%})")
    for datum, von, betreff, ordner in sorted(proben, key=lambda x: str(x[0])):
        print(f"{str(datum)[:10]} | {(von or '')[:40]} | {(betreff or '')[:60]} | {ordner}")

if __name__ == "__main__":
    main()
