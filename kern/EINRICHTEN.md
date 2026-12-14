# hestia-Kern einrichten und mit Open WebUI verbinden

## 1. Kern starten

Führe in der lokalen Shell aus:

```
cd /Users/hubi/git/hestia/git/launchd && ./installieren.sh kern
```

Beim ersten Start legt der Kern ein Kennwort im Schlüsselbund an (Eintrag `hestia-kern`) und erzeugt die Tabelle für Aufträge. Das Protokoll liegt in `~/Documents/hestia/kern.log`.

## 2. Kennwort in die Zwischenablage

```
security find-generic-password -s hestia-kern -a hestia -w | pbcopy
```

## 3. Werkzeug in Open WebUI anlegen

1. Open WebUI öffnen: `http://localhost:3000`.
2. Links „Arbeitsbereich“, dort „Werkzeuge“, dann das Pluszeichen (neues Werkzeug).
3. Den Inhalt der Datei `/Users/hubi/git/hestia/git/kern/openwebui_tool.py` einfügen. Zum Kopieren in die Zwischenablage:

```
pbcopy < /Users/hubi/git/hestia/git/kern/openwebui_tool.py
```

4. Speichern. Danach beim Werkzeug das Zahnrad („Valves“) öffnen und im Feld `token` das Kennwort aus Schritt 2 einfügen.
5. In einem neuen Chat unten über das Pluszeichen das Werkzeug „hestia“ aktivieren. Als Modell `qwen4:35b-a3b-nvfp4` wählen.

## 4. Ausprobieren

- „Wie ist der Stand bei hestia?“
- „Suche in meinem Archiv, was ich zu Little Snitch beschlossen habe.“ (nur mit Daten im Archiv)
- „Verorte die Anzeigen im Ordner /Users/hubi/git/hestia/Webseiten Bildersuche, nur die ersten zwei.“

Die Menünamen von Open WebUI sind nicht aus deiner Oberfläche belegt. Weicht etwas ab, mache einen Screenshot nach `/Users/hubi/git/hestia/Austausch/`.
