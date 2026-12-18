"""Ändert einzelne Zellen eines Tabellenblatts direkt im Dateiinneren und hängt Zeilen an. Alles andere bleibt unberührt:
Farben, Rahmen, Zeichnungen, Pfeile, Spaltenbreiten. openpyxl darf vorhandene Dateien nur lesen, weil es beim Speichern Zeichnungen verliert."""
import copy, datetime, re, zipfile
from lxml import etree

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
RNS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
q = lambda t: "{%s}%s" % (NS, t)

def spalte_nr(ref: str) -> int:
    n = 0
    for z in re.match(r"[A-Z]+", ref).group(0): n = n * 26 + ord(z) - 64
    return n

def serie(wert) -> float:
    """Excel-Datumszahl."""
    d = wert if isinstance(wert, datetime.datetime) else datetime.datetime(wert.year, wert.month, wert.day)
    delta = d - datetime.datetime(1899, 12, 30)
    return delta.days + delta.seconds / 86400

class Blatt:
    def __init__(self, pfad: str, name: str):
        with zipfile.ZipFile(pfad) as z:
            self.infos = z.infolist(); self.teile = {i.filename: z.read(i.filename) for i in self.infos}
        wb = etree.fromstring(self.teile["xl/workbook.xml"]); rels = etree.fromstring(self.teile["xl/_rels/workbook.xml.rels"])
        rid = next((s.get("{%s}id" % RNS) for s in wb.find(q("sheets")) if s.get("name") == name), None)
        if rid is None: raise KeyError(f"Blatt {name} fehlt")
        ziel = next(r.get("Target") for r in rels if r.get("Id") == rid)
        self.pfad = ziel.lstrip("/") if ziel.startswith("/") else "xl/" + ziel
        self.ws = etree.fromstring(self.teile[self.pfad])
        self.daten = self.ws.find(q("sheetData"))
        self.st = etree.fromstring(self.teile["xl/styles.xml"])
        self._fuellungen, self._stile = {}, {}

    def letzte_zeile(self) -> int:
        return max((int(r.get("r")) for r in self.daten), default=0)

    def zeile(self, nr: int):
        for r in self.daten:
            if int(r.get("r")) == nr: return r
            if int(r.get("r")) > nr:
                neu = etree.Element(q("row"), r=str(nr)); r.addprevious(neu); return neu
        return etree.SubElement(self.daten, q("row"), r=str(nr))

    def zelle(self, ref: str):
        r = self.zeile(int(re.search(r"\d+", ref).group(0))); r.attrib.pop("spans", None)
        for c in r:
            if c.get("r") == ref: return c
            if spalte_nr(c.get("r")) > spalte_nr(ref):
                neu = etree.Element(q("c"), r=ref); c.addprevious(neu); return neu
        return etree.SubElement(r, q("c"), r=ref)

    def setze(self, ref: str, wert):
        """Wert eintragen, das Zellformat bleibt. Datum und Zahl als Zahl, Text als Text, None leert die Zelle."""
        c = self.zelle(ref)
        for k in list(c): c.remove(k)
        c.attrib.pop("t", None)
        if wert is None or (isinstance(wert, str) and wert == ""): return
        if isinstance(wert, (datetime.datetime, datetime.date)): wert = serie(wert)
        if isinstance(wert, (int, float)) and not isinstance(wert, bool):
            etree.SubElement(c, q("v")).text = repr(float(wert)) if isinstance(wert, float) else str(wert)
        else:
            c.set("t", "inlineStr")
            t = etree.SubElement(etree.SubElement(c, q("is")), q("t")); t.text = str(wert)
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")

    def stile_von_zeile(self, nr: int) -> dict:
        """Spaltenbuchstabe -> Formatnummer der Zellen einer vorhandenen Zeile."""
        return {re.match(r"[A-Z]+", c.get("r")).group(0): c.get("s") for c in self.zeile(nr)}

    def zeile_anhaengen(self, werte: dict, stile: dict) -> int:
        """Neue Zeile ganz unten. werte: Spaltenbuchstabe -> Wert. stile: Spaltenbuchstabe -> Formatnummer."""
        nr = self.letzte_zeile() + 1
        for sp in sorted(set(stile) | set(werte), key=spalte_nr):
            c = self.zelle(f"{sp}{nr}")
            if stile.get(sp) is not None: c.set("s", stile[sp])
            if sp in werte: self.setze(f"{sp}{nr}", werte[sp])
        dim = self.ws.find(q("dimension"))
        if dim is not None:
            anfang, _, ende = dim.get("ref").partition(":")
            if ende:
                sp = re.match(r"[A-Z]+", ende).group(0)
                dim.set("ref", f"{anfang}:{sp}{nr}")
        return nr

    def fuell_stil(self, basis, farbe: str) -> str:
        """Formatnummer eines Formats wie `basis`, aber mit Hintergrundfarbe (RRGGBB). Schrift, Zahlenformat und Rand bleiben."""
        basis = int(basis or 0)
        if (basis, farbe) in self._stile: return self._stile[(basis, farbe)]
        fills, xfs = self.st.find(q("fills")), self.st.find(q("cellXfs"))
        if farbe not in self._fuellungen:
            f = etree.SubElement(fills, q("fill")); pf = etree.SubElement(f, q("patternFill"), patternType="solid")
            etree.SubElement(pf, q("fgColor"), rgb="FF" + farbe); etree.SubElement(pf, q("bgColor"), indexed="64")
            fills.set("count", str(len(fills))); self._fuellungen[farbe] = len(fills) - 1
        xf = copy.deepcopy(xfs[basis]); xf.set("fillId", str(self._fuellungen[farbe])); xf.set("applyFill", "1")
        xfs.append(xf); xfs.set("count", str(len(xfs)))
        self._stile[(basis, farbe)] = str(len(xfs) - 1)
        return self._stile[(basis, farbe)]

    def fuelle(self, ref: str, farbe: str):
        c = self.zelle(ref); c.set("s", self.fuell_stil(c.get("s"), farbe))

    def spaltenbreite(self, nr: int, breite: float):
        """Breite einer Spalte setzen. Gilt die vorhandene Angabe für mehrere Spalten, wird sie geteilt."""
        cols = self.ws.find(q("cols"))
        if cols is None:
            cols = etree.Element(q("cols")); self.daten.addprevious(cols)
        for c in list(cols):
            lo, hi = int(c.get("min")), int(c.get("max"))
            if lo <= nr <= hi:
                if lo < nr:
                    v = copy.deepcopy(c); v.set("max", str(nr - 1)); c.addprevious(v)
                if hi > nr:
                    n = copy.deepcopy(c); n.set("min", str(nr + 1)); c.addnext(n)
                c.set("min", str(nr)); c.set("max", str(nr)); c.set("width", str(breite)); c.set("customWidth", "1"); return
        neu = etree.Element(q("col"), min=str(nr), max=str(nr), width=str(breite), customWidth="1")
        nach = [c for c in cols if int(c.get("min")) > nr]
        (nach[0].addprevious(neu) if nach else cols.append(neu))

    def speichern(self, ziel: str):
        self.teile["xl/styles.xml"] = etree.tostring(self.st, xml_declaration=True, encoding="UTF-8", standalone=True)
        self.teile[self.pfad] = etree.tostring(self.ws, xml_declaration=True, encoding="UTF-8", standalone=True)
        with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
            for i in self.infos: z.writestr(i.filename, self.teile[i.filename])
