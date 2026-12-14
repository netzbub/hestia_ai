# hestia: Umzug auf einen neuen Mac

Grundsatz: Der Umzug hängt nicht am OrbStack-Speicherort, sondern an den verschlüsselten Sicherungen in `~/Documents/- hestia/hestia/sicherung/` und am Schlüssel im Schlüsselbund (Eintrag `hestia-sicherung`, Kopie in 1Password).

## Am alten Mac

1. `/Users/hubi/git/hestia/git/db/sichern.sh` ausführen (frische Sicherung).
2. Prüfen, dass im Schlüsselbund `hestia-sicherung` und `hestia-db` stehen, sonst Kopie aus 1Password bereithalten.

## Am neuen Mac

1. Migrationsassistent: `~/git` und `~/Documents` mitnehmen (nicht `~/Library/Group Containers`, das ist der OrbStack-Speicher und wird neu aufgebaut).
2. OrbStack installieren und einmal starten. Einstellungen wie in `docs/orbstack-einstellungen.md`. Den Einhängepunkt `~/OrbStack` auf die hestia-Ordnung umleiten. Getestet am 15.12.2026, es funktioniert: OrbStack hängt danach in `~/Documents/- hestia/OrbStack` ein (Hinweis eines OrbStack-Entwicklers in der [Anfrage 239](https://github.com/orbstack/orbstack/issues/239)). Ablauf: OrbStack mit `orb stop` ganz beenden (das Beenden in der Menüleiste genügt nicht, weil „Keep running when menu bar app is quit“ an ist). Ein vorhandener Ordner `~/OrbStack` ist schreibgeschützt und lässt sich nicht umbenennen, er muss zuerst entfernt werden. Dann `ln -s "$HOME/Documents/- hestia/OrbStack" ~/OrbStack` und `orb start`.
3. Little Snitch: Die Regelgruppe „Hestia“ von Hand anlegen (Ablage > Neue lokale Regelgruppe, Regeln nach `little-snitch/hestia-lokal.lsrules`). Einen Import aus der Datei bietet die Version nicht, die Oberfläche beschreibt der Skill `/sk-ls`.
4. Datenbank starten: `/Users/hubi/git/hestia/git/db/start.sh`
5. Neueste Sicherung einspielen: `/Users/hubi/git/hestia/git/db/wiederherstellen.sh "$HOME/Documents/- hestia/hestia/sicherung/<neueste Datei>"`
6. Ollama installieren, Modelle laden (`qwen4:35b-a3b-nvfp4`, `qwen3-coder-next`). Dafür nicht die Sperre abschalten, sondern nur die Freigabe für `ollama.ai, ollama.com` und den Speicherserver einschalten und danach wieder ausschalten.
7. Wächter und Auswerter einrichten: `launchd/installieren.sh waechter`, dann `launchd/installieren.sh auswerter`.
8. Prüfen: `auswerter/probe.sh` und `waechter/waechter.sh`.

## Alternative: Volume als Ganzes

Bei gestopptem Container: `orb docker volume export hestia_hestia-daten datei.tar.zst`, am neuen Mac `orb docker volume import datei.tar.zst` ([OrbStack-Dokumentation](https://docs.orbstack.dev/docker/file-sharing)). Die Datei enthält die Datenbank unverschlüsselt, nur kurz und nicht in Documents liegen lassen. Der Weg über die Sicherung ist robuster, weil er auch bei neuer Postgres-Version funktioniert.
