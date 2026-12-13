#!/usr/bin/env python3
"""hestia Verortung, Stufe A: Hinweise auf den Standort einer Immobilienanzeige sammeln (rein lokal).

Liest Safari-Webarchive von Anzeigen, zieht Anzeigentext und Bilder heraus, lässt das lokale Bildmodell (Ollama,
nur 127.0.0.1) jedes Bild beschreiben und fasst Text und Bildhinweise zu einem Bericht je Anzeige zusammen.
Nichts geht ins Netz. Aufruf:  stufe_a.py [Ordner] [--nur N]   (Standard: ~/git/hestia/Webseiten Bildersuche)
Ergebnis:  <Ordner>/Ergebnis-A/<nr>-<name>.md
"""
import argparse, base64, hashlib, html as H, json, os, plistlib, re, subprocess, sys, tempfile, urllib.request
from pathlib import Path

OLLAMA = os.environ.get("HESTIA_OLLAMA", "http://127.0.0.1:11434")
MODELL = os.environ.get("HESTIA_MODELL", "qwen4:35b-a3b-nvfp4")
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
MIN_BYTES = 40_000     # kleinere Bilder sind Logos, Symbole, Vorschauen
MAX_BILDER = 16

BILD_SCHEMA = {"type": "object", "required": ["ansicht", "gebaeudetyp", "merkmale", "orientierung", "text_im_bild"], "properties": {
    "ansicht": {"type": "string", "enum": ["aussen", "innen", "garten", "umgebung", "grundriss", "karte", "sonstiges"]},
    "gebaeudetyp": {"type": "string"},
    "merkmale": {"type": "array", "items": {"type": "string"}},        # Dach, Fassade, Fenster, Gauben, Balkone, Material
    "orientierung": {"type": "array", "items": {"type": "string"}},    # Nachbarn, Straße, Hang, Wald, Turm, Berge, Aussicht
    "text_im_bild": {"type": "array", "items": {"type": "string"}}}}   # Schilder, Hausnummern, Straßennamen, Kennzeichen

BERICHT_SCHEMA = {"type": "object", "required": ["ort", "stadtteil", "lagehinweise", "strassen_oder_punkte", "suchbegriffe", "sicherheit"], "properties": {
    "ort": {"type": "string"}, "stadtteil": {"type": "string"},
    "lagehinweise": {"type": "array", "items": {"type": "string"}},
    "strassen_oder_punkte": {"type": "array", "items": {"type": "string"}},
    "suchbegriffe": {"type": "array", "items": {"type": "string"}},
    "sicherheit": {"type": "string", "enum": ["gering", "mittel", "hoch"]}}}

def sichtbarer_text(h: str) -> str:
    h = re.sub(r"(?is)<(script|style|noscript|svg).*?</\1>", " ", h)
    h = re.sub(r"(?s)<[^>]+>", "\n", h)
    return "\n".join(z.strip() for z in H.unescape(h).splitlines() if z.strip())

def inhalt(text: str) -> str:
    """Den Anzeigenteil ohne Navigation und Formulare: ab der zweiten Titelzeile bis 'Weitere Services'."""
    z = text.splitlines()
    if not z: return ""
    titel = z[0]
    start = next((i for i in range(1, len(z)) if z[i] == titel), 0)
    ende = next((i for i in range(start, len(z)) if z[i] == "Weitere Services"), len(z))
    return "\n".join(z[start:ende])[:14000]

def archiv_lesen(pfad: Path):
    d = plistlib.load(open(pfad, "rb"))
    haupt = d["WebMainResource"]
    text = sichtbarer_text(haupt["WebResourceData"].decode("utf-8", "replace"))
    uuids = set(UUID.findall(haupt["WebResourceData"].decode("utf-8", "replace")))
    bilder = {}
    for s in d.get("WebSubresources", []):
        if s.get("WebResourceMIMEType", "").startswith("image/") and len(s["WebResourceData"]) >= MIN_BYTES:
            sha = hashlib.sha256(s["WebResourceData"]).hexdigest()
            bilder.setdefault(sha, s["WebResourceData"])
    return haupt["WebResourceURL"], text, uuids, list(bilder.values())

def lose_bilder(ordner: Path, uuids):
    return [p for p in sorted(ordner.iterdir()) if p.suffix.lower() in {".webp", ".jpg", ".jpeg", ".png"}
            and p.name.split(".")[0].split("-2")[0] in uuids and p.stat().st_size >= MIN_BYTES]

def als_jpeg(daten: bytes, suffix: str) -> bytes:
    """Bild verkleinert als JPEG (macOS-Werkzeug sips), damit das Modell jedes Format versteht."""
    with tempfile.TemporaryDirectory() as t:
        quelle, ziel = Path(t) / f"q{suffix}", Path(t) / "z.jpg"
        quelle.write_bytes(daten)
        subprocess.run(["/usr/bin/sips", "-s", "format", "jpeg", "-Z", "1280", str(quelle), "--out", str(ziel)],
                       capture_output=True, check=True)
        return ziel.read_bytes()

def endung(daten: bytes) -> str:
    return ".webp" if daten[:4] == b"RIFF" else ".png" if daten[:4] == b"\x89PNG" else ".jpg"

def modell(nachrichten, schema):
    body = {"model": MODELL, "stream": False, "think": False, "format": schema, "options": {"temperature": 0}, "messages": nachrichten}
    req = urllib.request.Request(OLLAMA + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1200) as r:
        return json.loads(json.loads(r.read())["message"]["content"])

def bild_beschreiben(jpeg: bytes):
    frage = ("Beschreibe dieses Foto aus einer Immobilienanzeige sachlich für die Standortsuche. Nenne nur, was sichtbar ist: "
             "Gebäudetyp, bauliche Merkmale, Umgebung und Orientierungspunkte, lesbare Schilder oder Hausnummern. Nichts erfinden.")
    return modell([{"role": "user", "content": frage, "images": [base64.b64encode(jpeg).decode()]}], BILD_SCHEMA)

def bericht(text: str, bildnotizen):
    frage = ("Du hilfst, die Lage einer Immobilie zu finden, deren genaue Adresse die Anzeige nicht nennt. "
             "Werte Anzeigentext und Bildnotizen aus. Nenne Ort, Stadtteil, alle Lagehinweise des Textes (Himmelsrichtung, "
             "Ortsrand, Nachbarn, Entfernungen, Straßen, Orientierungspunkte) und Straßen oder Punkte, die sich daraus ergeben könnten. "
             "Suchbegriffe sind kurze Wortfolgen für eine Karten- oder Bildersuche. Erfinde keine Straßennamen. "
             "Sicherheit: hoch nur bei einem genannten Straßennamen.\n\nANZEIGENTEXT:\n" + text +
             "\n\nBILDNOTIZEN:\n" + json.dumps(bildnotizen, ensure_ascii=False))
    return modell([{"role": "user", "content": frage}], BERICHT_SCHEMA)

def dateiname(nr: int, pfad: Path) -> str:
    return f"{nr:02d}-" + re.sub(r"[^A-Za-z0-9äöüÄÖÜß]+", "-", pfad.stem)[:50].strip("-")

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("ordner", nargs="?", default="/Users/hubi/git/hestia/Webseiten Bildersuche")
    ap.add_argument("--nur", type=int, help="nur die ersten N Anzeigen")
    a = ap.parse_args(argv)
    ordner = Path(a.ordner); ziel = ordner / "Ergebnis-A"; ziel.mkdir(exist_ok=True)
    archive = sorted(ordner.glob("*.webarchive"))[: a.nur]
    for nr, pfad in enumerate(archive, 1):
        url, text, uuids, eingebettet = archiv_lesen(pfad)
        quellen = [(p.read_bytes(), p.suffix.lower(), p.name) for p in lose_bilder(ordner, uuids)]
        quellen += [(d, endung(d), f"eingebettet-{i}") for i, d in enumerate(eingebettet, 1)]
        quellen = quellen[:MAX_BILDER]
        notizen = []
        for daten, suffix, name in quellen:
            try:
                n = bild_beschreiben(als_jpeg(daten, suffix)); n["datei"] = name; notizen.append(n)
            except Exception as e:
                print(f"  Bild {name}: {e}", file=sys.stderr)
        relevant = [n for n in notizen if n["ansicht"] in {"aussen", "garten", "umgebung", "karte"}]
        b = bericht(inhalt(text), relevant)
        md = [f"# {pfad.stem}", "", f"Quelle: {url.split('?')[0]}", "", f"Ort: {b['ort']}  ·  Stadtteil: {b['stadtteil']}  ·  Sicherheit: {b['sicherheit']}", "",
              "## Lagehinweise aus dem Text", *[f"- {x}" for x in b["lagehinweise"]], "",
              "## Straßen oder Punkte als Kandidaten", *[f"- {x}" for x in b["strassen_oder_punkte"]], "",
              "## Suchbegriffe", *[f"- {x}" for x in b["suchbegriffe"]], "",
              f"## Bilder ({len(notizen)} ausgewertet, {len(relevant)} mit Außen- oder Umgebungsbezug)"]
        for n in notizen:
            md += [f"- {n['datei']}: {n['ansicht']}, {n['gebaeudetyp']}; " + "; ".join(n["merkmale"] + n["orientierung"]) +
                   (f"; Text im Bild: {', '.join(n['text_im_bild'])}" if n["text_im_bild"] else "")]
        (ziel / (dateiname(nr, pfad) + ".md")).write_text("\n".join(md) + "\n", encoding="utf-8")
        print(f"{nr}/{len(archive)} {pfad.stem[:50]}: {len(notizen)} Bilder, Sicherheit {b['sicherheit']}")
    print("Fertig. Berichte in", ziel)

if __name__ == "__main__":
    main()
