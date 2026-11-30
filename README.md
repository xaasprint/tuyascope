# TuyaScope

**DE** – TuyaScope ist eine kleine Desktop-App, um Tuya-Geräte im eigenen Netz
zu identifizieren. Sie zeigt Geräte mit Name, IP-Adresse, MAC und Local Key,
kann mehrere Scans speichern und durchsucht sie nach Name, IP oder MAC.

**EN** – TuyaScope is a small desktop app for identifying Tuya devices on your
local network. It shows each device with its name, IP address, MAC and local
key, keeps multiple scans and lets you search by name, IP or MAC.

## Funktionen / Features

### Deutsch

- **Wizard** – führt durch die Einrichtung des Tuya-IoT-Kontos und lädt die
  Geräteliste inklusive Local Keys.
- **Scan** – im eigenen Netz per Broadcast oder per Force-Scan in einem
  anderen Netzwerk/VLAN.
- **Snapshots** – mehrere Scans mit Datum und Notiz speichern und durchsuchen.
- **Suche** – Treffer nach Name, IP oder MAC (MAC wird normalisiert).
- **Local Keys** – können angezeigt und in die Zwischenablage kopiert werden,
  z. B. für LocalTuya in Home Assistant.
- **Import** – vorhandene TinyTuya-Dateien (`snapshot.json`, `devices.json`)
  übernehmen und bestehende Scans ergänzen.
- **Oberfläche** – hell/dunkel, deutsche Bedienung.

### English

- **Wizard** – guides you through setting up your Tuya IoT account and loads
  the device list including local keys.
- **Scan** – broadcast on your own network or force-scan a different
  network/VLAN.
- **Snapshots** – save and search multiple scans with date and notes.
- **Search** – find devices by name, IP or MAC (MAC is normalised).
- **Local keys** – view and copy them, e.g. for LocalTuya in Home Assistant.
- **Import** – reuse existing TinyTuya `snapshot.json` / `devices.json` files.
- **Interface** – light/dark theme, German UI.

## Installation

### Linux (Debian, Ubuntu, Linux Mint)

```bash
git clone https://github.com/xaasprint/tuyascope.git
cd tuyascope
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
./start.sh
```

Falls `python3-venv` nicht installiert ist:

```bash
python3 -m pip install --target .deps -r requirements.txt
./start.sh
```

**EN** – If `python3-venv` is unavailable, use the `pip --target .deps`
variant above; `start.sh` detects both setups automatically.

### Windows / macOS

Python 3.9 oder neuer installieren, dann im Projektordner:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt   # Windows: .venv\Scripts\pip.exe
python3 -m tuyascope.app                    # Windows: .venv\Scripts\python.exe -m tuyascope.app
```

**EN** – Use Python 3.9+, create a virtual environment, install
`requirements.txt` and run `python -m tuyascope.app`.

## Nutzung / Usage

**DE** – Beim ersten Start den Wizard durchlaufen: Tuya-IoT-Projekt anlegen,
Smart-Life-Konto verknüpfen und API Key, Secret, Region sowie eine Device-ID
eintragen. Danach im Tab **Scan** entweder das lokale Netz abhören oder
**Anderes Netz/VLAN** wählen, das Subnetz eintragen und den Scan starten
(Enter genügt). Ergebnisse lassen sich als Snapshot speichern; die Suche
findet Geräte über alle Snapshots hinweg. Die Local Keys stehen unter
**Einstellungen**.

**EN** – On first start, run the wizard: create a Tuya IoT project, link your
Smart Life account and enter API key, secret, region and one device ID. Then
open **Scan** and either listen on the local network or select **Different
network/VLAN**, enter the subnet and start the scan (Enter works). Results can
be saved as snapshots; **Search** covers all snapshots. Local keys are shown
under **Settings**.

## Datenschutz / Privacy

**DE** – Alle Daten bleiben lokal auf deinem Rechner. Die App liest nur Geräte
aus und steuert nichts. Die Tuya-Cloud wird ausschließlich einmalig für die
Einrichtung verwendet. Zugangsdaten und Local Keys liegen in einer Datei mit
eingeschränkten Rechten (`0600`).

**EN** – All data stays on your machine. The app only reads device data and
never controls devices. The Tuya cloud is used only during setup. Credentials
and local keys are stored in a file with restricted permissions (`0600`).

## Lizenz / License

GPL-3.0. Die App nutzt [TinyTuya](https://github.com/jasonacox/tinytuya)
(MIT-Lizenz) als Abhängigkeit. / The app uses TinyTuya (MIT licence) as a
dependency.
