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

def buchstabe(n: int) -> str:
    s = ""
    while n: n, r = divmod(n - 1, 26); s = chr(65 + r) + s
    return s

REF = re.compile(r"(?<![A-Za-z0-9_.!\]])((?:'(?:[^']|'')+'|[A-Za-z0-9_.]+)!)?(\$?[A-Z]{1,3}\$?\d+(?::\$?[A-Z]{1,3}\$?\d+)?|\$?[A-Z]{1,3}:\$?[A-Z]{1,3})(?![A-Za-z0-9_(])")

def _schiebe_teil(teil: str, ab: int, k: int) -> str:
    """Spaltenbuchstaben in einem Bezug wie $B$3, B3:D9 oder B:D verschieben, wenn sie ab Spalte `ab` liegen."""
    def eins(m):
        n = spalte_nr(m.group(2))
        return m.group(1) + (buchstabe(n + k) if n >= ab else m.group(2))
    return re.sub(r"(\$?)([A-Z]{1,3})(?=\$?\d|:|$)", eins, teil)

def schiebe_formel(f: str, ab: int, k: int, blatt: str, eigenes: bool) -> str:
    """Bezüge in einer Formel verschieben. eigenes=True: Bezüge ohne Blattnamen gehören zu diesem Blatt. Texte in Anführungszeichen bleiben."""
    teile = re.split(r'("(?:[^"]|"")*")', f)
    def ersetze(m):
        pre = m.group(1)
        if pre:
            name = pre[:-1]; name = name[1:-1].replace("''", "'") if name.startswith("'") else name
            if name != blatt: return m.group(0)
        elif not eigenes: return m.group(0)
        return (pre or "") + _schiebe_teil(m.group(2), ab, k)
    return "".join(t if i % 2 else REF.sub(ersetze, t) for i, t in enumerate(teile))

def schiebe_bereiche(text: str, ab: int, k: int) -> str:
    """Leerzeichen-getrennte Bereichsliste wie in sqref verschieben."""
    return " ".join(_schiebe_teil(x, ab, k) for x in text.split())

FORMEL_TAGS = {"f", "formula", "formula1", "formula2", "definedName"}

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
        self._name = name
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

    def belegte_spalten(self) -> set:
        """Nummern aller Spalten, in denen eine Zelle einen Wert oder eine Formel hat."""
        return {spalte_nr(c.get("r")) for r in self.daten for c in r if len(c)}

    def spalten_einfuegen(self, ab: int, k: int):
        """k leere Spalten vor Spalte `ab` einfügen, wie Excel es tut: Zellen, Formeln, verbundene Zellen, bedingte Formate, Gültigkeiten,
        Filter, Spaltenbreiten, Zeichnungen, Notizen und Bezüge aus anderen Blättern, Diagrammen und Namen werden mitverschoben."""
        if k <= 0: return
        rels_pfad = self.pfad.rsplit("/", 1)[0] + "/_rels/" + self.pfad.rsplit("/", 1)[1] + ".rels"
        ziele = []
        if rels_pfad in self.teile:
            basis = self.pfad.rsplit("/", 1)[0]
            for r in etree.fromstring(self.teile[rels_pfad]):
                t = r.get("Target")
                if r.get("TargetMode") == "External": continue
                teile = (basis + "/" + t).split("/"); norm = []
                for x in teile:
                    if x == "..": norm.pop()
                    elif x and x != ".": norm.append(x)
                ziele.append("/".join(norm) if not t.startswith("/") else t.lstrip("/"))
        for t in ziele:
            if "/tables/" in t:
                tab = etree.fromstring(self.teile[t]); a, _, e = tab.get("ref").partition(":")
                if spalte_nr(a) < ab <= spalte_nr(e or a):
                    raise ValueError("Im Blatt liegt eine Excel-Tabelle über der Einfügestelle; Spalten werden nicht eingefügt.")
        name = self._name
        # dieses Blatt
        for el in self.ws.iter():
            if not isinstance(el.tag, str): continue
            tag = etree.QName(el).localname
            if tag == "c": el.set("r", _schiebe_teil(el.get("r"), ab, k))
            elif tag == "row": el.attrib.pop("spans", None)
            for att in ("ref", "sqref", "activeCell", "topLeftCell"):
                if el.get(att) and tag not in ("col",): el.set(att, schiebe_bereiche(el.get(att), ab, k))
            if tag in FORMEL_TAGS and el.text: el.text = schiebe_formel(el.text, ab, k, name, True)
        af = self.ws.find(q("autoFilter"))
        if af is not None:
            start = spalte_nr(af.get("ref"))            # schon verschoben; Spalten vor der Einfügestelle behalten ihre Nummer
            if start < ab:
                for fc in af.findall(q("filterColumn")):
                    if start + int(fc.get("colId")) >= ab: fc.set("colId", str(int(fc.get("colId")) + k))
        for pane in self.ws.iter(q("pane")):
            if pane.get("xSplit") and float(pane.get("xSplit")) >= ab - 1 and pane.get("state") in ("frozen", "frozenSplit"):
                pane.set("xSplit", str(int(float(pane.get("xSplit"))) + k))
        cols = self.ws.find(q("cols"))
        if cols is not None:
            for c in list(cols):
                lo, hi = int(c.get("min")), int(c.get("max"))
                if lo >= ab: c.set("min", str(lo + k)); c.set("max", str(hi + k))
                elif hi >= ab:
                    n = copy.deepcopy(c); c.set("max", str(ab - 1)); n.set("min", str(ab + k)); n.set("max", str(hi + k)); c.addnext(n)
        # Zeichnungen, Notizen und Tabellen dieses Blatts
        for t in ziele:
            if t not in self.teile: continue
            if "/drawings/" in t and t.endswith(".xml"):
                d = etree.fromstring(self.teile[t])
                for el in d.iter():
                    if isinstance(el.tag, str) and etree.QName(el).localname == "col" and el.text and int(el.text) >= ab - 1:
                        el.text = str(int(el.text) + k)
                self.teile[t] = etree.tostring(d, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif "/comments" in t or "/tables/" in t or "threadedComment" in t:
                d = etree.fromstring(self.teile[t])
                for el in d.iter():
                    if isinstance(el.tag, str) and el.get("ref"): el.set("ref", schiebe_bereiche(el.get("ref"), ab, k))
                self.teile[t] = etree.tostring(d, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif t.endswith(".vml"):
                v = self.teile[t].decode("utf-8", "replace")
                v = re.sub(r"(<x:Column>)(\d+)(</x:Column>)", lambda m: m.group(1) + str(int(m.group(2)) + k if int(m.group(2)) >= ab - 1 else int(m.group(2))) + m.group(3), v)
                def anker(m):
                    w = [x.strip() for x in m.group(2).split(",")]
                    for i in (0, 4):
                        if len(w) > i and w[i].isdigit() and int(w[i]) >= ab - 1: w[i] = str(int(w[i]) + k)
                    return m.group(1) + ", ".join(w) + m.group(3)
                v = re.sub(r"(<x:Anchor>)([^<]*)(</x:Anchor>)", anker, v)
                self.teile[t] = v.encode("utf-8")
        # Bezüge auf dieses Blatt aus anderen Blättern, Diagrammen und Namen
        for t in list(self.teile):
            if t == self.pfad or not t.endswith(".xml"): continue
            if not (t.startswith("xl/worksheets/") or t.startswith("xl/charts/") or t == "xl/workbook.xml"): continue
            if name.encode() not in self.teile[t] and name.replace("&", "&amp;").encode() not in self.teile[t]: continue
            d = etree.fromstring(self.teile[t]); geaendert = False
            for el in d.iter():
                if isinstance(el.tag, str) and etree.QName(el).localname in FORMEL_TAGS and el.text:
                    neu = schiebe_formel(el.text, ab, k, name, False)
                    if neu != el.text: el.text = neu; geaendert = True
            if geaendert: self.teile[t] = etree.tostring(d, xml_declaration=True, encoding="UTF-8", standalone=True)

    def speichern(self, ziel: str):
        self.teile["xl/styles.xml"] = etree.tostring(self.st, xml_declaration=True, encoding="UTF-8", standalone=True)
        self.teile[self.pfad] = etree.tostring(self.ws, xml_declaration=True, encoding="UTF-8", standalone=True)
        with zipfile.ZipFile(ziel, "w", zipfile.ZIP_DEFLATED) as z:
            for i in self.infos: z.writestr(i.filename, self.teile[i.filename])
