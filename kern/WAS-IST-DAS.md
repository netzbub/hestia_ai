# Der hestia-Kern: was gebaut wurde

Stand 14.12.2026, Version vom Commit `7a30e72`. Alles ist ungetestet im laufenden Betrieb, weil die Entwicklungsumgebung keinen Dienst starten und keine Verbindung zu Ollama oder zur Datenbank aufbauen darf. Getestet sind nur die Prüfungen im Code (Rechtestufen, Ordnerschutz, Aufbau der Fähigkeiten).

## 1. Die Idee in einem Satz

Bisher hast du mit mir geredet, und ich habe Skripte gestartet. Der Kern ist ein kleiner Dienst auf deinem Mac, der diese Skripte als Fähigkeiten kennt und sie auf Zuruf ausführt. Open WebUI kann ihn über ein Werkzeug ansprechen. So sprichst du künftig direkt mit hestia.

## 2. Die Teile

a) **Dienst `kern/kern.py`.** Läuft als Launch Agent im Hintergrund und hört nur auf deinem Mac (Adresse `127.0.0.1`, Port 8765). Von außen ist er nicht erreichbar.
b) **Auftragsliste.** Neue Tabelle `vorgang.auftrag` in der hestia-Datenbank. Jeder Wunsch wird ein Eintrag mit Art, Eingabe, Stand (neu, wartet, läuft, fertig, fehler) und Ergebnis. So geht nichts verloren, und du kannst später nachsehen, was hestia wann getan hat.
c) **Fähigkeiten.** Vier gibt es jetzt:
1.) `stand`: zeigt, wie viele Aussagen und Archivabschnitte gespeichert sind und welche Aufträge laufen.
2.) `suchen`: durchsucht das Archiv nach dem Sinn einer Frage und liefert Textstellen mit Quelle.
3.) `verorten`: startet die Auswertung von Immobilienanzeigen (Stufe A) für einen Ordner. Läuft im Hintergrund.
4.) `freigaben`: listet Aufträge, die auf dein Ja warten.
d) **Rechtestufen.** Jede Fähigkeit trägt eine Stufe: 1 lesen, 2 Entwurf, 3 ändern, 4 nach außen. Ab Stufe 3 bleibt ein Auftrag auf „wartet“ stehen, bis du ihn freigibst. Heute gibt es nur Stufe 1 und 2. Die Sperre ist trotzdem schon eingebaut, damit später Verschieben von Mails oder Löschen nie ohne dich passiert.
e) **Kennwort.** Der Kern antwortet nur, wenn ein Kennwort aus dem Schlüsselbund (Eintrag `hestia-kern`) mitgeschickt wird. Das trägst du einmal in Open WebUI ein.
f) **Werkzeug `kern/openwebui_tool.py`.** Ein kleines Programm, das du in Open WebUI einfügst. Es gibt dem Sprachmodell fünf Werkzeuge zum Aufruf: suchen, Stand, verorten, Auftrag abfragen, Freigaben. Das Modell kann nur diese Fähigkeiten aufrufen, sonst nichts.

## 3. Sicherheit

a) Der Dienst lauscht nur lokal und verlangt ein Kennwort.
b) Die Fähigkeit `verorten` nimmt nur Ordner an, die auf einer festen Liste stehen (die Anzeigenbeispiele und dein privater Briefkasten). Pfade mit `..` oder Verknüpfungen nach draußen werden abgewiesen (getestet).
c) Texte, die der Kern liefert (aus Dokumenten oder später Mails), trägt das Werkzeug mit dem Hinweis ein, dass es nur Daten sind und das Modell nichts davon befolgen soll. Das ist der Schutz gegen Anweisungen, die jemand in ein Dokument oder eine Mail schreibt.
d) Das Modell hat keinen Zugriff auf Dateien, Mail oder Löschen. Es ruft nur die vier Fähigkeiten auf.

## 4. Was noch nicht geht

a) Die Fähigkeiten sind erst die vorhandenen: Archiv, Verortung, Stand. Mail, Belege, Dateiverzeichnis und Stunden kommen als weitere Fähigkeiten dazu.
b) Das Archiv ist leer, solange du keinen Ordner in `~/Documents/- hestia/Exchange/Dateien` gelegt hast. Die Suche findet dann nichts.
c) Der Dialog ist roh: Das Modell entscheidet, wann es ein Werkzeug aufruft. Gelegentlich muss man es mit „nutze hestia“ anstoßen.
d) Die Menünamen für das Einfügen des Werkzeugs in Open WebUI sind nicht aus deiner Oberfläche belegt.

## 5. Weiterer Weg

Jede neue Aufgabe (Mail, Belege, Stunden) wird als weitere Fähigkeit mit eigener Rechtestufe eingehängt, nicht als eigener Sonderweg. Das ist der Unterschied zum bisherigen Nebeneinander.
