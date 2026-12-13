# OrbStack-Einstellungen für hestia

Settings > General: "Automatically download updates" aus (Updates von Hand, Little Snitch sperrt OrbStack ohnehin). "Start at login" und "Keep running when menu bar app is quit" an.
Settings > Docker: "Expose ports to LAN" aus.
Settings > Machines: "Expose ports to LAN" aus ("Expose SSH server to LAN" bleibt aus).
Settings > Storage: "Include data in Time Machine backups" aus (laufende Datenbankdateien sind in einer Zeitmaschinen-Sicherung nicht verlässlich, gesichert wird per sichern.sh).
Alles andere unverändert (Kubernetes aus, Memory limit 70 GiB reicht).
