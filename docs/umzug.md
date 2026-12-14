# hestia: Umzug auf einen neuen Mac

Grundsatz: Der Umzug hängt nicht am OrbStack-Speicherort, sondern an den verschlüsselten Sicherungen in `~/Documents/- hestia/hestia/sicherung/` und am Schlüssel im Schlüsselbund (Eintrag `hestia-sicherung`, Kopie in 1Password).

## Am alten Mac

1. `/Users/hubi/git/hestia/git/db/sichern.sh` ausführen (frische Sicherung).
2. Prüfen, dass im Schlüsselbund `hestia-sicherung` und `hestia-db` stehen, sonst Kopie aus 1Password bereithalten.

## Am neuen Mac

1. Migrationsassistent: `~/git` und `~/Documents` mitnehmen (nicht `~/Library/Group Containers`, das ist der OrbStack-Speicher und wird neu aufgebaut).
2. OrbStack installieren und einmal starten. Einstellungen wie in `docs/orbstack-einstellungen.md`. Den Einhängepunkt `~/OrbStack` auf die hestia-Ordnung umleiten (Behelf von Hubertus, siehe [OrbStack-Anfrage 239](https://github.com/orbstack/orbstack/issues/239)): OrbStack beenden, einen vorhandenen Ordner `~/OrbStack` umbenennen, dann `ln -s "$HOME/Documents/- hestia/Orbstack" ~/OrbStack` und OrbStack starten.
3. Little Snitch: `little-snitch/hestia-lokal.lsrules` importieren (Little Snitch > Rule Groups > Import).
4. Datenbank starten: `/Users/hubi/git/hestia/git/db/start.sh`
5. Neueste Sicherung einspielen: `/Users/hubi/git/hestia/git/db/wiederherstellen.sh "$HOME/Documents/- hestia/hestia/sicherung/<neueste Datei>"`
6. Ollama installieren, Modelle laden (`qwen4:35b-a3b-nvfp4`, `qwen3-coder-next`), Little-Snitch-Gruppe dafür kurz abschalten.
7. Wächter und Auswerter einrichten: `launchd/installieren.sh waechter`, dann `launchd/installieren.sh auswerter`.
8. Prüfen: `auswerter/probe.sh` und `waechter/waechter.sh`.

## Alternative: Volume als Ganzes

Bei gestopptem Container: `orb docker volume export hestia_hestia-daten datei.tar.zst`, am neuen Mac `orb docker volume import datei.tar.zst` ([OrbStack-Dokumentation](https://docs.orbstack.dev/docker/file-sharing)). Die Datei enthält die Datenbank unverschlüsselt, nur kurz und nicht in Documents liegen lassen. Der Weg über die Sicherung ist robuster, weil er auch bei neuer Postgres-Version funktioniert.
