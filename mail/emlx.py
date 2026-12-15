"""Liest den Kopf einer Mail aus einer .emlx-Datei von Apple Mail, ohne die ganze Datei zu laden (Anhänge bleiben ungelesen)."""
import email.utils, os, re
from email.header import decode_header, make_header
from email.parser import BytesHeaderParser
from email import policy

KOPF_BYTES = 65536

def _text(wert) -> str:
    """Kopfzeile als Text. Kodierte Wörter (=?UTF-8?...) werden aufgelöst. Kaputte Zeilen bleiben unverändert und lösen keinen Fehler aus."""
    if wert is None: return ""
    roh = str(wert)
    try:
        roh = str(make_header(decode_header(roh)))
    except Exception:
        pass
    return " ".join(roh.replace("\x00", "").split())   # NUL-Zeichen kann die Datenbank nicht speichern

def message_id(roh) -> str:
    m = re.search(r"<([^>]+)>", _text(roh))
    return (m.group(1) if m else _text(roh)).strip("<> \t").lower()

def lies_kopf(pfad: str, max_bytes: int = KOPF_BYTES) -> dict:
    """Message-ID, Datum, Absender, Empfänger, Betreff, Größe und ob die Mail nur teilweise geladen ist."""
    with open(pfad, "rb") as f:
        daten = f.read(max_bytes)
    erste_zeile, _, rest = daten.partition(b"\n")
    try:
        laenge = int(erste_zeile.strip())
        rest = rest[:laenge]
    except ValueError:
        pass   # kein Längenkopf: Rest unverändert auswerten
    kopf = BytesHeaderParser(policy=policy.compat32).parsebytes(rest)   # kein Adress-Parser: kaputte Kopfzeilen lösen keinen Fehler aus
    datum = None
    try:
        d = email.utils.parsedate_to_datetime(_text(kopf["Date"]))
        datum = d if d.tzinfo else d.replace(tzinfo=None)
    except Exception:
        pass
    return {"message_id": message_id(kopf["Message-ID"]), "datum": datum, "von": _text(kopf["From"]), "an": _text(kopf["To"]),
            "cc": _text(kopf["Cc"]), "betreff": _text(kopf["Subject"]), "inhaltstyp": _text(kopf["Content-Type"]).lower(), "groesse": os.path.getsize(pfad),
            "teilweise": pfad.endswith(".partial.emlx")}

def ordner_aus_pfad(relativ: str):
    """Aus dem Pfad unterhalb von V10: (Konto, Ordnerpfad). Verschachtelte Postfächer enden jeweils auf .mbox."""
    teile = relativ.split("/")
    ordner = [t[:-5] for t in teile[1:] if t.endswith(".mbox")]
    return teile[0], "/".join(ordner)
