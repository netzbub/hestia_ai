# hestia.ai

<p align="center">
  <a href="https://github.com/netzbub/hestia_ai"><img src="https://img.shields.io/badge/github-repo-blue?logo=github" alt="GitHub repo"></a>
  <img src="https://img.shields.io/github/v/tag/netzbub/hestia_ai?label=version&color=blue" alt="version">
  <img src="https://img.shields.io/github/license/netzbub/hestia_ai?color=olive&cacheSeconds=3600" alt="license">
  <img src="https://img.shields.io/github/last-commit/netzbub/hestia_ai?color=blueviolet" alt="last commit">
  <img src="https://img.shields.io/github/issues/netzbub/hestia_ai?color=yellow" alt="open issues">
  <img src="https://img.shields.io/badge/macOS-15%2B-000000?logo=apple&logoColor=white" alt="macOS 15+">
  <img src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11">
  <img src="https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL with pgvector">
  <img src="https://img.shields.io/badge/Ollama-local_only-000000" alt="Ollama, local only">
  <img src="https://img.shields.io/badge/Claude_Code-built_with-D97757?logo=claude&logoColor=white" alt="built with Claude Code">
</p>

***Just A Rather Better Intelligent System*** *(JARBIS) — a local-first AI workbench that keeps your data at home.*

**English** · [Deutsch](#deutsch)

## English

**hestia_ai** is the foundation of a personal AI assistant for a one-person office. Everything runs on one Mac: a local database collects knowledge over time, a local language model sorts incoming material into it, and nothing leaves the machine unless a rule explicitly allows it.

The name: *Hestia*, the Greek goddess of the hearth — the fire at the centre of the house that stays at home. The tagline plays on J.A.R.V.I.S. (*Just A Rather Very Intelligent System*): a rather *better* one, because it stays on your own machine.

### Principles

- **Local first.** Personal data is processed by local programs and local models only. Cloud assistants never see the database.
- **Workbench, not autonomous agent.** A fixed pipeline with AI at defined steps. Deterministic code does the calculating, the model reads and sorts.
- **Default deny.** A Little Snitch rule group blocks OrbStack, Ollama and Python from the network. Exceptions are added per domain, nothing more.
- **Two mailboxes.** A shared mailbox lets cloud chats hand in lessons learned and read back only what a fixed filter has released. A private mailbox is read by the local model only and nothing from it is ever released.
- **Originals stay untouched.** Processed files are moved, never deleted.

### What is in the box

| Part | Folder | What it does |
|:--|:--|:--|
| Database | `db/` | PostgreSQL with pgvector in an OrbStack container, password in the macOS keychain, encrypted backups and restore |
| Mailbox evaluator | `auswerter/` | Reads the mailboxes, lets a local model extract statements, stores them, releases only what passes a fixed filter (IP, e-mail, phone, IBAN, credentials) |
| Services | `launchd/` | Launch agents: Ollama bound to 127.0.0.1, evaluator, watchdog, file trace |
| Watchdog | `waechter/` | Checks the services every five minutes, traces files |
| Network lock | `little-snitch/` | Rule groups: local only, plus image downloads from GitHub |
| Core | `kern/` | Job list, capabilities with rights levels and approvals, local API for Open WebUI |
| Web UI | `openwebui/` | Open WebUI on `localhost:3000` talking to local Ollama |
| Docs | `docs/` | OrbStack settings, moving to a new Mac |

### Requirements

- Apple Silicon Mac with macOS 15 or later, enough memory for the chosen model
- [OrbStack](https://orbstack.dev), [Ollama](https://ollama.com), Python 3.11 (Homebrew), `pdftotext` (Poppler) for PDF files
- Little Snitch (optional but recommended) for the network lock

### Setup

```
git clone git@github.com:netzbub/hestia_ai.git
cd hestia_ai
db/start.sh
launchd/installieren.sh ollama
launchd/installieren.sh auswerter
launchd/installieren.sh waechter
```

The launch agent files contain absolute paths of the original machine (`/Users/hubi/...`). Adjust them to your user name and clone location before installing. Models: a chat model of your choice in Ollama and `nomic-embed-text` for document search.

### Status

Version 0.1.0 is the foundation: database, evaluator with both mailboxes, local model, network lock, Open WebUI. Planned next: locating real-estate listings from photos and text (address candidates for land value lookup), file catalogue, receipts, time sheets.

### Licence

MIT, see `LICENSE`.

## Deutsch

**hestia_ai** ist die Grundlage eines persönlichen KI-Assistenten für ein Einzelbüro. Alles läuft auf einem Mac: Eine lokale Datenbank sammelt mit der Zeit Wissen, ein lokales Sprachmodell sortiert Eingehendes hinein, und nichts verlässt den Rechner, solange keine Regel es ausdrücklich erlaubt.

Der Name: *Hestia*, die griechische Göttin des Herdfeuers, das im Zentrum des Hauses bleibt. Der Untertitel spielt auf J.A.R.V.I.S. an (*Just A Rather Very Intelligent System*): ein eher *besseres* System, weil es auf dem eigenen Rechner bleibt.

### Grundsätze

- **Lokal zuerst.** Persönliche Daten verarbeiten nur lokale Programme und lokale Modelle. Cloud-Assistenten sehen die Datenbank nie.
- **Werkbank, kein autonomer Agent.** Ein fester Ablauf mit KI an festgelegten Stellen. Gerechnet wird mit deterministischem Code, das Modell liest und ordnet.
- **Alles gesperrt, Ausnahmen einzeln.** Eine Little-Snitch-Regelgruppe sperrt OrbStack, Ollama und Python gegen das Netz. Ausnahmen gibt es je Domain und nicht mehr.
- **Zwei Briefkästen.** Ein gemeinsamer Briefkasten nimmt Erkenntnisse von Cloud-Chats auf und gibt nur zurück, was ein fester Filter freigibt. Ein privater Briefkasten wird nur vom lokalen Modell gelesen, nichts daraus wird je freigegeben.
- **Originale bleiben unberührt.** Verarbeitete Dateien werden verschoben, nie gelöscht.

### Bestandteile

| Teil | Ordner | Aufgabe |
|:--|:--|:--|
| Datenbank | `db/` | PostgreSQL mit pgvector in einem OrbStack-Container, Passwort im macOS-Schlüsselbund, verschlüsselte Sicherung und Wiederherstellung |
| Briefkasten-Auswerter | `auswerter/` | Liest die Briefkästen, lässt ein lokales Modell Aussagen herausziehen, speichert sie, gibt nur frei, was einen festen Filter besteht (IP, E-Mail, Telefon, IBAN, Zugangsdaten) |
| Dienste | `launchd/` | Launch Agents: Ollama nur auf 127.0.0.1, Auswerter, Wächter, Dateispur |
| Wächter | `waechter/` | Prüft die Dienste alle fünf Minuten, verfolgt Dateien |
| Netzsperre | `little-snitch/` | Regelgruppen: nur lokal, dazu Abbild-Downloads von GitHub |
| Kern | `kern/` | Auftragsliste, Fähigkeiten mit Rechtestufen und Freigaben, lokale Schnittstelle für Open WebUI |
| Oberfläche | `openwebui/` | Open WebUI auf `localhost:3000`, spricht mit dem lokalen Ollama |
| Dokumentation | `docs/` | OrbStack-Einstellungen, Umzug auf einen neuen Mac |

### Voraussetzungen

- Mac mit Apple Silicon und macOS 15 oder neuer, genug Arbeitsspeicher für das gewählte Modell
- [OrbStack](https://orbstack.dev), [Ollama](https://ollama.com), Python 3.11 (Homebrew), `pdftotext` (Poppler) für PDF-Dateien
- Little Snitch (optional, empfohlen) für die Netzsperre

### Einrichtung

```
git clone git@github.com:netzbub/hestia_ai.git
cd hestia_ai
db/start.sh
launchd/installieren.sh ollama
launchd/installieren.sh auswerter
launchd/installieren.sh waechter
```

Die Launch-Agent-Dateien enthalten absolute Pfade des ursprünglichen Rechners (`/Users/hubi/...`). Vor der Installation auf den eigenen Benutzernamen und den Ort des Klons anpassen. Modelle: ein Chatmodell nach Wahl in Ollama und `nomic-embed-text` für die Dokumentensuche.

### Stand

Version 0.1.0 ist das Fundament: Datenbank, Auswerter mit beiden Briefkästen, lokales Modell, Netzsperre, Open WebUI. Als Nächstes geplant: Immobilien-Verortung aus Fotos und Anzeigentext (Adresskandidaten für den Bodenrichtwert), Dateiverzeichnis, Belege, Stundenlisten.

### Lizenz

MIT, siehe `LICENSE`.
