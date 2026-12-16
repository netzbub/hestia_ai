"""hestia Kategorien angleichen: bringt die Kategorien einer Kontenliste in die Form "Bereich GA/GE Zweck".

Bereich ist Büro, Privat oder Auto. GA heißt Geldausgang (Ausgabe), GE Geldeingang (Einnahme).
Zuerst gilt eine Zuordnung, die Hubertus geprüft hat (alt -> neu). Für alles Übrige wendet das Programm einfache Regeln an:
Tippfehler berichtigen, Bereich und GA/GE an den Anfang stellen. Was sich so nicht klären lässt, bleibt unverändert und wird als "klären" gemeldet.
Die Zuordnung steht in einer Excel-Datei von Hubertus und gehört nicht ins Repository.
"""

TIPPFEHLER = {"bü": "Büro", "bür": "Büro", "brü": "Büro", "bürpo": "Büro", "bürü": "Büro", "büroi": "Büro", "buero": "Büro",
              "priavt": "Privat", "prrivat": "Privat", "goco": "Coco", "wiederruf": "Widerruf", "wiederrufen": "Widerrufen",
              "restaurnt": "Restaurant", "haushalkt": "Haushalt", "bruttp": "brutto", "hardeware": "Hardware", "erstttung": "Erstattung",
              "versichertung": "Versicherung", "busgeld": "Bußgeld", "friedrike": "Friederike", "teiweise": "teilweise"}
BEREICHE = {"büro": "Büro", "privat": "Privat", "auto": "Auto"}
GAGE = {"ga": "GA", "ge": "GE"}

def sauber(text) -> str:
    return " ".join(str(text).split()) if text is not None else ""

def normiere(text, zuordnung: dict | None = None):
    """Rückgabe: (neue Kategorie, Art, Hinweis). Art: leer, zugeordnet, ok, Schreibweise, Reihenfolge, klären."""
    t = sauber(text)
    if not t: return "", "leer", ""
    if zuordnung:
        z = zuordnung.get(t.lower())
        if z is not None: return z, "zugeordnet", ""
    teile = [TIPPFEHLER.get(x.lower(), x) for x in t.split(" ")]
    i_b = next((i for i, x in enumerate(teile[:3]) if x.lower() in BEREICHE), None)
    i_g = next((i for i, x in enumerate(teile[:4]) if x.lower() in GAGE), None)
    if i_b is None or i_g is None:
        return t, "klären", "Bereich oder GA/GE nicht eindeutig zu erkennen"
    rest = [x for i, x in enumerate(teile) if i not in (i_b, i_g)]
    neu = " ".join([BEREICHE[teile[i_b].lower()], GAGE[teile[i_g].lower()]] + rest)
    if neu == t: return neu, "ok", ""
    return neu, ("Reihenfolge" if sorted(neu.lower().split()) == sorted(" ".join(teile).lower().split()) and neu.split()[:2] != teile[:2] else "Schreibweise"), ""
