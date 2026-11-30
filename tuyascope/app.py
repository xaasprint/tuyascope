"""PyQt5-Oberfläche von TuyaScope: Wizard, Scan, Snapshots und Suche."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from PyQt5.QtCore import QSettings, QThread, Qt, pyqtSignal
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QStackedWidget,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import __version__, cloud, importer, scanner, search, storage, theme
from .models import DeviceRow


class Worker(QThread):
    """Führt eine Funktion im Hintergrund aus, damit die GUI nicht blockiert."""

    result = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, func, *args, **kwargs):
        super().__init__()
        self._func = func
        self._args = args
        self._kwargs = kwargs

    def run(self):
        try:
            self.result.emit(self._func(*self._args, **self._kwargs))
        except Exception as exc:  # pylint: disable=broad-except
            self.failed.emit(str(exc))


def _title(text: str) -> QLabel:
    label = QLabel(text)
    font = QFont()
    font.setBold(True)
    font.setPointSize(12)
    label.setFont(font)
    return label


def _link_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setOpenExternalLinks(True)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextBrowserInteraction)
    return label


def _table_row(table: QTableWidget, row: int, values: list[str]) -> None:
    for column, value in enumerate(values):
        item = QTableWidgetItem(value)
        item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
        table.setItem(row, column, item)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        storage.init_db()
        self.setWindowTitle(f"TuyaScope {__version__}")
        self.resize(1080, 720)

        self._settings = QSettings("TuyaScope", "TuyaScope")
        self._worker = None
        self._cloud_devices: list[dict] = []
        self._scan_rows: list[DeviceRow] = []
        self._scan_mode = "local"
        self._scan_subnet = ""

        self._build_ui()
        self._apply_theme(bool(self._settings.value("dark", False, type=bool)))
        self._load_credentials_into_form()
        self._refresh_snapshots()
        # Bereits eingerichtet? Dann direkt in die Suche, nicht in den Wizard.
        self.tabs.setCurrentIndex(2 if storage.has_setup() else 0)

    # ------------------------------------------------------------------ UI

    def _build_ui(self):
        tabs = QTabWidget()
        self.setCentralWidget(tabs)
        self.tabs = tabs
        tabs.addTab(self._wizard_page(), "Einrichtung")
        tabs.addTab(self._scan_page(), "Scan")
        tabs.addTab(self._search_page(), "Suche")
        tabs.addTab(self._settings_page(), "Einstellungen")

        view_menu = self.menuBar().addMenu("Ansicht")
        self._dark_action = view_menu.addAction("Dunkles Design")
        self._dark_action.setCheckable(True)
        self._dark_action.triggered.connect(self._toggle_theme)
        self._log_action = view_menu.addAction("Scan-Protokoll anzeigen")
        self._log_action.setCheckable(True)
        self._log_action.setChecked(False)
        self._log_action.toggled.connect(self._toggle_scan_log)
        self.scan_log.setVisible(False)

    def _wizard_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)

        self.wizard_stack = QStackedWidget()
        self.wizard_stack.addWidget(self._wizard_intro())
        self.wizard_stack.addWidget(self._wizard_credentials())
        self.wizard_stack.addWidget(self._wizard_app_link())
        self.wizard_stack.addWidget(self._wizard_test())
        self.wizard_stack.addWidget(self._wizard_done())
        layout.addWidget(self.wizard_stack)

        buttons = QHBoxLayout()
        self.wizard_back = QPushButton("Zurück")
        self.wizard_next = QPushButton("Weiter")
        self.wizard_back.clicked.connect(self._wizard_back_clicked)
        self.wizard_next.clicked.connect(self._wizard_next_clicked)
        buttons.addStretch(1)
        buttons.addWidget(self.wizard_back)
        buttons.addWidget(self.wizard_next)
        layout.addLayout(buttons)
        self._update_wizard_buttons()
        return page

    def _wizard_intro(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Willkommen bei TuyaScope"))
        layout.addWidget(
            _link_label(
                "Dieser Wizard richtet den Zugriff auf deine Tuya-Geräte ein. "
                "Danach kannst du scannen, Snapshots speichern und nach Name, IP "
                "oder MAC suchen.<br><br><b>Du brauchst:</b>"
                "<br>• ein Smart-Life-Konto mit gepaarten Geräten"
                "<br>• dein Handy zum Scannen eines QR-Codes"
                "<br>• einen Browser für das Tuya-IoT-Portal"
            )
        )
        layout.addWidget(
            _link_label(
                "Hinweis: Die Einrichtung beim Tuya-Portal lässt sich nicht "
                "vollständig automatisieren – der Wizard führt dich Schritt für "
                "Schritt hindurch und prüft am Ende die Zugangsdaten."
            )
        )
        layout.addStretch(1)
        return page

    def _wizard_credentials(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Schritt 1: Tuya-IoT-Projekt"))
        layout.addWidget(
            _link_label(
                'Öffne <a href="https://iot.tuya.com/">iot.tuya.com</a>, '
                "lege ein Entwicklerkonto an (Account Type: „Skip this step...“) "
                "und gehe zu <b>Cloud → Create Cloud Project</b>."
                "<br>• Region wählen (für Deutschland meist <b>Central Europe</b>)"
                "<br>• Konfigurationsassistent überspringen"
                "<br>• Unter <b>Overview</b>: Access ID/Client ID und Access Secret kopieren"
                "<br>• Unter <b>Devices</b>: Device-ID eines beliebigen Geräts kopieren"
            )
        )
        form = QVBoxLayout()
        self.api_key_edit = QLineEdit()
        self.api_key_edit.setPlaceholderText("Access ID / Client ID")
        self.api_secret_edit = QLineEdit()
        self.api_secret_edit.setPlaceholderText("Access Secret / Client Secret")
        self.api_secret_edit.setEchoMode(QLineEdit.Password)
        self.region_combo = QComboBox()
        self.region_combo.addItems(theme.REGIONS)
        self.device_id_edit = QLineEdit()
        self.device_id_edit.setPlaceholderText("Device ID eines registrierten Geräts")
        form.addWidget(QLabel("API Key:"))
        form.addWidget(self.api_key_edit)
        form.addWidget(QLabel("API Secret:"))
        form.addWidget(self.api_secret_edit)
        form.addWidget(QLabel("Region:"))
        form.addWidget(self.region_combo)
        form.addWidget(QLabel("Beispiel-Device-ID:"))
        form.addWidget(self.device_id_edit)
        layout.addLayout(form)
        layout.addStretch(1)
        return page

    def _wizard_app_link(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Schritt 2: Smart-Life-Konto verknüpfen"))
        layout.addWidget(
            _link_label(
                "Im Tuya-IoT-Projekt: <b>Devices → Link Tuya App Account → "
                "Add App Account</b>. „Automatic“ und „Read Only Status“ wählen "
                "und den QR-Code mit der Smart-Life-App scannen "
                "(Reiter <b>Me</b> → QR-Button oben rechts)."
            )
        )
        layout.addWidget(
            _link_label(
                "Danach sollten alle Geräte in der Geräteliste des Projekts "
                "erscheinen. Falls nicht: Region im Projekt ändern "
                "(z. B. eu ↔ eu-w) und erneut versuchen.<br><br>"
                "Unter <b>Service API</b> müssen <code>IoT Core</code> und "
                "<code>Authorization</code> abonniert sein. Das IoT-Core-Trial "
                "läuft nach etwa einem Monat ab und kann kostenlos verlängert "
                "werden."
            )
        )
        layout.addStretch(1)
        return page

    def _wizard_test(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Schritt 3: Verbindung testen"))
        layout.addWidget(
            _link_label(
                "TuyaScope holt jetzt die komplette Geräteliste (Name, ID, MAC, "
                "Local Key) aus der Cloud. Es werden keine Geräte gesteuert."
            )
        )
        self.test_button = QPushButton("Verbindung testen")
        self.test_button.clicked.connect(self._test_connection)
        layout.addWidget(self.test_button)
        self.test_status = QLabel("Noch nicht getestet.")
        self.test_status.setWordWrap(True)
        layout.addWidget(self.test_status)
        self.test_devices = QPlainTextEdit()
        self.test_devices.setReadOnly(True)
        self.test_devices.setPlaceholderText("Gefundene Geräte erscheinen hier …")
        layout.addWidget(self.test_devices)
        return page

    def _wizard_done(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Schritt 4: Fertig"))
        self.done_label = QLabel(
            "Die Zugangsdaten werden in ~/.local/share/TuyaScope/tuya.json "
            "mit Rechten 0600 gespeichert. Snapshots enthalten keine Keys."
        )
        self.done_label.setWordWrap(True)
        layout.addWidget(self.done_label)
        layout.addStretch(1)
        return page

    def _scan_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Netzwerk scannen"))

        mode_box = QHBoxLayout()
        self.radio_local = QRadioButton("Gleiches Netz (Broadcast)")
        self.radio_force = QRadioButton("Anderes Netz / VLAN (Force-Scan)")
        self.radio_local.setChecked(True)
        self.mode_group = QButtonGroup()
        self.mode_group.addButton(self.radio_local)
        self.mode_group.addButton(self.radio_force)
        mode_box.addWidget(self.radio_local)
        mode_box.addWidget(self.radio_force)
        layout.addLayout(mode_box)

        options = QHBoxLayout()
        options.addWidget(QLabel("Subnetz(e):"))
        self.subnet_edit = QLineEdit()
        self.subnet_edit.setPlaceholderText("192.168.3.0/24 (mehrere mit Komma)")
        self.subnet_edit.textChanged.connect(self._subnet_changed)
        self.subnet_edit.returnPressed.connect(self._start_scan)
        options.addWidget(self.subnet_edit, 1)
        options.addWidget(QLabel("Sekunden:"))
        self.seconds_spin = QSpinBox()
        self.seconds_spin.setRange(5, 120)
        self.seconds_spin.setValue(18)
        options.addWidget(self.seconds_spin)
        self.scan_button = QPushButton("Scan starten")
        self.scan_button.clicked.connect(self._start_scan)
        options.addWidget(self.scan_button)
        layout.addLayout(options)

        self.scan_status = QLabel("Bereit.")
        self.scan_status.setWordWrap(True)
        layout.addWidget(self.scan_status)

        self.all_devices_check = QCheckBox(
            "Geräte ohne Tuya-Daten anzeigen (IP-only, standardmäßig ausgeblendet)"
        )
        self.all_devices_check.toggled.connect(self._refresh_scan_table)
        layout.addWidget(self.all_devices_check)

        self.scan_log = QPlainTextEdit()
        self.scan_log.setReadOnly(True)
        self.scan_log.setPlaceholderText("Scan-Protokoll von TinyTuya …")
        self.scan_log.setMaximumHeight(140)
        layout.addWidget(self.scan_log)

        self.scan_table = QTableWidget(0, 6)
        self.scan_table.setHorizontalHeaderLabels(
            ["Name", "MAC", "IP", "Device ID", "Version", "Herkunft"]
        )
        self.scan_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.scan_table)

        save_box = QHBoxLayout()
        self.note_edit = QLineEdit()
        self.note_edit.setPlaceholderText("Notiz zum Snapshot (optional)")
        self.save_button = QPushButton("Als Snapshot speichern")
        self.save_button.setEnabled(False)
        self.save_button.clicked.connect(self._save_snapshot)
        self.keys_hint = QPushButton("Local Keys in Einstellungen")
        self.keys_hint.clicked.connect(lambda: self.tabs.setCurrentIndex(3))
        self.import_keys_hint = QPushButton("devices.json importieren …")
        self.import_keys_hint.clicked.connect(self._import_devices_json)
        save_box.addWidget(self.note_edit, 1)
        save_box.addWidget(self.import_keys_hint)
        save_box.addWidget(self.keys_hint)
        save_box.addWidget(self.save_button)
        layout.addLayout(save_box)
        return page

    def _search_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Gespeicherte Snapshots durchsuchen"))

        filters = QHBoxLayout()
        filters.addWidget(QLabel("Snapshot:"))
        self.snapshot_combo = QComboBox()
        self.snapshot_combo.currentIndexChanged.connect(self._refresh_results)
        filters.addWidget(self.snapshot_combo, 1)
        self.query_edit = QLineEdit()
        self.query_edit.setPlaceholderText("Suche nach Name, IP oder MAC …")
        self.query_edit.textChanged.connect(self._refresh_results)
        self.query_edit.returnPressed.connect(self._refresh_results)
        filters.addWidget(self.query_edit, 2)
        self.delete_button = QPushButton("Snapshot löschen")
        self.delete_button.clicked.connect(self._delete_snapshot)
        filters.addWidget(self.delete_button)
        layout.addLayout(filters)

        self.search_all_check = QCheckBox("Geräte ohne Tuya-Daten anzeigen")
        self.search_all_check.toggled.connect(self._refresh_results)
        layout.addWidget(self.search_all_check)

        import_box = QHBoxLayout()
        self.import_button = QPushButton("TinyTuya snapshot.json importieren …")
        self.import_button.clicked.connect(self._import_snapshot)
        import_box.addWidget(self.import_button)
        import_box.addStretch(1)
        layout.addLayout(import_box)

        self.result_table = QTableWidget(0, 6)
        self.result_table.setHorizontalHeaderLabels(
            ["Name", "MAC", "IP", "Device ID", "Snapshot", "Datum"]
        )
        self.result_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.result_table)
        self.result_count = QLabel("")
        layout.addWidget(self.result_count)
        return page

    def _settings_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.addWidget(_title("Einstellungen & Local Keys"))
        layout.addWidget(
            _link_label(
                "Zugangsdaten und Local Keys liegen in "
                "<code>~/.local/share/TuyaScope/tuya.json</code> (Rechte 0600). "
                "Die Local Keys werden z. B. für LocalTuya in Home Assistant "
                "benötigt. Snapshots enthalten bewusst keine Keys."
            )
        )

        form = QFormLayout()
        self.set_api_key = QLineEdit()
        self.set_api_secret = QLineEdit()
        self.set_api_secret.setEchoMode(QLineEdit.Password)
        self.set_region = QComboBox()
        self.set_region.addItems(theme.REGIONS)
        self.set_device_id = QLineEdit()
        form.addRow("API Key:", self.set_api_key)
        form.addRow("API Secret:", self.set_api_secret)
        form.addRow("Region:", self.set_region)
        form.addRow("Beispiel-Device-ID:", self.set_device_id)
        layout.addLayout(form)

        buttons = QHBoxLayout()
        save_button = QPushButton("Zugangsdaten speichern")
        save_button.clicked.connect(self._save_settings)
        self.wizard_again_button = QPushButton("Wizard erneut öffnen")
        self.wizard_again_button.clicked.connect(self._open_wizard_again)
        self.import_devices_button = QPushButton("TinyTuya devices.json importieren …")
        self.import_devices_button.clicked.connect(self._import_devices_json)
        self.keys_button = QPushButton("Local Keys anzeigen")
        self.keys_button.setCheckable(True)
        self.keys_button.toggled.connect(self._refresh_key_table)
        buttons.addWidget(save_button)
        buttons.addWidget(self.wizard_again_button)
        buttons.addWidget(self.import_devices_button)
        buttons.addWidget(self.keys_button)
        layout.addLayout(buttons)

        self.key_table = QTableWidget(0, 5)
        self.key_table.setHorizontalHeaderLabels(
            ["Name", "Device ID", "MAC", "IP", "Local Key"]
        )
        self.key_table.horizontalHeader().setStretchLastSection(True)
        self.key_table.doubleClicked.connect(self._copy_key)
        layout.addWidget(self.key_table)

        self.settings_status = QLabel(
            "Doppelklick auf einen Local Key kopiert ihn in die Zwischenablage."
        )
        layout.addWidget(self.settings_status)
        return page

    # ------------------------------------------------------------- Wizard

    def _update_wizard_buttons(self):
        index = self.wizard_stack.currentIndex()
        self.wizard_back.setEnabled(index > 0)
        self.wizard_next.setText("Fertig" if index == 4 else "Weiter")

    def _load_credentials_into_form(self):
        data = storage.load_credentials()
        self.api_key_edit.setText(data.get("api_key", ""))
        self.api_secret_edit.setText(data.get("api_secret", ""))
        region = data.get("region", "")
        if region in theme.REGIONS:
            self.region_combo.setCurrentText(region)
        self.device_id_edit.setText(data.get("device_id", ""))
        if hasattr(self, "set_api_key"):
            self.set_api_key.setText(data.get("api_key", ""))
            self.set_api_secret.setText(data.get("api_secret", ""))
            if data.get("region") in theme.REGIONS:
                self.set_region.setCurrentText(data["region"])
            self.set_device_id.setText(data.get("device_id", ""))
            self._refresh_key_table()

    def _wizard_back_clicked(self):
        index = self.wizard_stack.currentIndex()
        if index > 0:
            self.wizard_stack.setCurrentIndex(index - 1)
            self._update_wizard_buttons()

    def _wizard_next_clicked(self):
        index = self.wizard_stack.currentIndex()
        if index == 1:
            if not (
                self.api_key_edit.text().strip()
                and self.api_secret_edit.text().strip()
                and self.device_id_edit.text().strip()
            ):
                QMessageBox.warning(
                    self, "TuyaScope", "Bitte API Key, Secret und Device-ID eintragen."
                )
                return
        if index == 3 and not self._cloud_devices:
            QMessageBox.warning(self, "TuyaScope", "Bitte zuerst verbinden testen.")
            return
        if index == 4:
            self._finish_wizard()
            return
        self.wizard_stack.setCurrentIndex(index + 1)
        self._update_wizard_buttons()

    def _test_connection(self):
        self.test_button.setEnabled(False)
        self.test_status.setText("Verbinde mit der Tuya-Cloud …")
        self._worker = Worker(
            cloud.fetch_devices,
            self.api_key_edit.text().strip(),
            self.api_secret_edit.text().strip(),
            self.region_combo.currentText(),
            self.device_id_edit.text().strip(),
        )
        self._worker.result.connect(self._connection_ok)
        self._worker.failed.connect(self._connection_failed)
        self._worker.start()

    def _connection_ok(self, devices: list):
        self._cloud_devices = devices
        names = ", ".join(str(d.get("name") or d.get("id")) for d in devices[:20])
        if len(devices) > 20:
            names += f" … (+{len(devices) - 20})"
        self.test_status.setStyleSheet("")
        self.test_status.setText(f"{len(devices)} Geräte gefunden.")
        self.test_devices.setPlainText(names or "Keine Geräte im Konto.")
        self.test_button.setEnabled(True)
        self.done_label.setText(
            f"{len(devices)} Geräte werden gespeichert. Zugangsdaten: "
            "~/.local/share/TuyaScope/tuya.json (0600)."
        )

    def _connection_failed(self, message: str):
        self._cloud_devices = []
        hint = ""
        if "1010" in message or "permission" in message.lower():
            hint = (
                "\n\nTipp: IoT-Core-Trial abgelaufen? Unter Cloud → Project "
                "Management → Upgrade IoT Core Plan verlängern."
            )
        self.test_status.setText(f"Fehler: {message}{hint}")
        self.test_status.setStyleSheet("color: #d9534f;")
        self.test_devices.clear()
        self.test_button.setEnabled(True)

    def _finish_wizard(self):
        try:
            # Nur die Zugangsdaten aktualisieren – die Geräteliste (mit
            # importierten Local Keys) bleibt erhalten und wird ergänzt.
            storage.update_credentials(
                api_key=self.api_key_edit.text().strip(),
                api_secret=self.api_secret_edit.text().strip(),
                region=self.region_combo.currentText(),
                device_id=self.device_id_edit.text().strip(),
            )
            if self._cloud_devices:
                storage.import_devices_json(self._cloud_devices)
        except OSError as exc:
            QMessageBox.critical(self, "TuyaScope", f"Speichern fehlgeschlagen: {exc}")
            return
        self._load_credentials_into_form()
        self._refresh_key_table()
        self.tabs.setCurrentIndex(1)
        QMessageBox.information(
            self,
            "TuyaScope",
            f"Einrichtung gespeichert ({len(storage.load_tuyadevices())} Geräte "
            "mit Local Keys). Du kannst jetzt scannen.",
        )

    # ------------------------------------------------------- Einstellungen

    def _save_settings(self):
        try:
            storage.update_credentials(
                api_key=self.set_api_key.text().strip(),
                api_secret=self.set_api_secret.text().strip(),
                region=self.set_region.currentText(),
                device_id=self.set_device_id.text().strip(),
            )
        except OSError as exc:
            QMessageBox.critical(self, "TuyaScope", f"Speichern fehlgeschlagen: {exc}")
            return
        self._load_credentials_into_form()
        self.settings_status.setText("Zugangsdaten gespeichert.")
        self.settings_status.setStyleSheet("")

    def _open_wizard_again(self):
        self._load_credentials_into_form()
        self.wizard_stack.setCurrentIndex(1)
        self._update_wizard_buttons()
        self.tabs.setCurrentIndex(0)

    def _import_devices_json(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "TinyTuya devices.json auswählen",
            str(Path.home() / "tinytuya"),
            "JSON-Dateien (*.json)",
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "TuyaScope", f"Datei nicht lesbar: {exc}")
            return
        if not isinstance(data, list):
            QMessageBox.warning(
                self, "TuyaScope", "Erwartet wird eine JSON-Liste (devices.json)."
            )
            return
        count = storage.import_devices_json(data)
        self._load_credentials_into_form()
        self._refresh_key_table()
        QMessageBox.information(
            self, "TuyaScope", f"{count} Geräte aus devices.json übernommen."
        )

    def _refresh_key_table(self, *_args):
        if not hasattr(self, "key_table"):
            return
        devices = storage.load_cloud_devices()
        show = self.keys_button.isChecked() if hasattr(self, "keys_button") else False
        # Falls die IP noch nicht in tuya.json steht, aus gespeicherten Scans
        # nach Device ID / MAC nachschlagen.
        ip_by_id: dict[str, str] = {}
        ip_by_mac: dict[str, str] = {}
        for row in storage.get_devices():
            if not row.ip:
                continue
            ip_by_id.setdefault(row.device_id, row.ip)
            ip_by_mac.setdefault(search.norm_mac(row.mac), row.ip)

        self.key_table.setRowCount(0)
        for index, device in enumerate(devices):
            self.key_table.insertRow(index)
            key = str(device.get("key") or "")
            ip = (
                str(device.get("ip") or device.get("last_ip") or "")
                or ip_by_id.get(str(device.get("id") or ""), "")
                or ip_by_mac.get(search.norm_mac(str(device.get("mac") or "")), "")
            )
            _table_row(
                self.key_table,
                index,
                [
                    str(device.get("name") or ""),
                    str(device.get("id") or ""),
                    str(device.get("mac") or ""),
                    ip,
                    key if show else ("•" * min(len(key), 16) if key else ""),
                ],
            )
        self.key_table.resizeColumnsToContents()
        if hasattr(self, "settings_status") and not self.settings_status.text().startswith(
            "Local Key kopiert"
        ):
            with_keys = sum(1 for d in devices if d.get("key"))
            with_ip = sum(1 for row in range(self.key_table.rowCount())
                          if self.key_table.item(row, 3).text())
            self.settings_status.setText(
                f"{len(devices)} Geräte · {with_keys} Local Keys · {with_ip} mit IP"
            )

    def _copy_key(self, index):
        if index.column() != 4:
            return
        item = self.key_table.item(index.row(), 4)
        if item is None:
            return
        key = storage.load_cloud_devices()[index.row()].get("key", "")
        if key:
            QApplication.clipboard().setText(str(key))
            self.settings_status.setText("Local Key kopiert.")

    # -------------------------------------------------------------- Import

    def _import_snapshot(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "TinyTuya snapshot.json auswählen",
            str(Path.home()),
            "JSON-Dateien (*.json)",
        )
        if not path:
            return
        try:
            rows = importer.import_file(Path(path))
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, "TuyaScope", f"Import fehlgeschlagen: {exc}")
            return
        snapshot_id = storage.save_snapshot(
            rows, "import", "", f"Import: {Path(path).name}"
        )
        storage.update_device_ips(rows)
        self._refresh_key_table()
        self._refresh_snapshots()
        self.tabs.setCurrentIndex(2)
        self.result_count.setText(
            f"{len(rows)} Geräte aus {Path(path).name} importiert "
            f"(Snapshot #{snapshot_id})."
        )

    # --------------------------------------------------------------- Scan

    def _subnet_changed(self, text: str):
        # Sobald ein fremdes Netz eingetragen wird, ist der Broadcast-Modus
        # zwangsläufig falsch – direkt auf Force-Scan umschalten.
        if text.strip():
            self.radio_force.setChecked(True)

    def _start_scan(self):
        mode = "force" if self.radio_force.isChecked() else "local"
        subnet = self.subnet_edit.text().strip()
        if mode == "force" and not subnet:
            QMessageBox.warning(
                self, "TuyaScope", "Bitte ein Subnetz für den Force-Scan angeben."
            )
            return
        local_net = scanner.local_subnet()
        if mode == "local" and subnet:
            # Broadcast bleibt im eigenen Subnetz – ein fremdes Zielnetz kommt nie an.
            if subnet.split(".")[:3] != local_net.split(".")[:3] and local_net:
                QMessageBox.warning(
                    self,
                    "TuyaScope",
                    f"Zielnetz {subnet} ist nicht dein lokales Netz ({local_net}). "
                    "Broadcasts kommen dort nicht an – bitte den Force-Scan-Modus "
                    "(Anderes Netz/VLAN) wählen und das Netz oben eintragen.",
                )
                return
        keys = len(storage.load_tuyadevices())
        self._scan_mode = mode
        self._scan_subnet = subnet
        self.scan_button.setEnabled(False)
        self.save_button.setEnabled(False)
        self.scan_status.setText(
            f"Scan läuft … ({mode}, {subnet or 'lokales Netz'}, {keys} Keys geladen)"
        )
        self._worker = Worker(
            scanner.scan, mode, subnet, self.seconds_spin.value()
        )
        self._worker.result.connect(self._scan_ok)
        self._worker.failed.connect(self._scan_failed)
        self._worker.start()

    def _scan_ok(self, rows: list):
        self._scan_rows = rows
        shown = search.visible_devices(rows, self.all_devices_check.isChecked())
        self._refresh_scan_table()
        keys = len(storage.load_tuyadevices())
        self.scan_status.setStyleSheet("")
        self.scan_status.setText(
            f"{len(rows)} Adressen · {len(shown)} mit Tuya-Daten · {keys} Keys geladen"
        )
        self.scan_log.setPlainText(
            f"[TuyaScope: {keys} Local Keys geladen]\n"
            + (scanner.LAST_LOG or "(keine Ausgabe von TinyTuya)")
        )
        if not shown:
            self.scan_status.setText(
                f"{len(rows)} Adressen gefunden, davon {len(shown)} mit Tuya-Daten "
                f"({keys} Keys geladen) – mit dem Kästchen oben kannst du alle anzeigen."
            )
        if not rows:
            self.scan_status.setText(
                "0 Geräte – bitte das Scan-Protokoll prüfen. Wenn die Geräte in "
                "einem anderen Subnetz liegen (lokal: "
                f"{scanner.local_subnet() or ' unbekannt'}), Force-Scan verwenden."
            )
        self.save_button.setEnabled(bool(rows))
        self.scan_button.setEnabled(True)

    def _refresh_scan_table(self):
        shown = search.visible_devices(
            self._scan_rows, self.all_devices_check.isChecked()
        )
        self.scan_table.setRowCount(0)
        for row_index, device in enumerate(shown):
            self.scan_table.insertRow(row_index)
            _table_row(
                self.scan_table,
                row_index,
                [
                    device.name,
                    device.mac,
                    device.ip,
                    device.device_id,
                    device.version,
                    search.origin_label(device.origin),
                ],
            )
        self.scan_table.resizeColumnsToContents()

    def _scan_failed(self, message: str):
        self.scan_status.setText(f"Scan fehlgeschlagen: {message}")
        self.scan_status.setStyleSheet("color: #d9534f;")
        self.scan_log.setPlainText(message)
        self.scan_status.setText(
            f"Scan fehlgeschlagen: {message} "
            "(Ansicht → Scan-Protokoll anzeigen zeigt Details)"
        )
        self.scan_button.setEnabled(True)

    def _save_snapshot(self):
        if not self._scan_rows:
            return
        snapshot_id = storage.save_snapshot(
            [asdict(device) for device in self._scan_rows],
            self._scan_mode,
            self._scan_subnet,
            self.note_edit.text().strip(),
        )
        storage.update_device_ips([asdict(device) for device in self._scan_rows])
        self._refresh_key_table()
        self._refresh_snapshots()
        self.tabs.setCurrentIndex(2)
        self.result_count.setText(f"Snapshot #{snapshot_id} gespeichert.")

    # -------------------------------------------------------------- Suche

    def _refresh_snapshots(self):
        current = self.snapshot_combo.currentData()
        self.snapshot_combo.blockSignals(True)
        self.snapshot_combo.clear()
        self.snapshot_combo.addItem("Alle Snapshots", None)
        snapshots = storage.list_snapshots()
        for snapshot in snapshots:
            self.snapshot_combo.addItem(snapshot.label(), snapshot.id)
        if current is not None:
            index = self.snapshot_combo.findData(current)
            if index >= 0:
                self.snapshot_combo.setCurrentIndex(index)
        self.snapshot_combo.blockSignals(False)
        self.delete_button.setEnabled(self.snapshot_combo.currentData() is not None)
        self._refresh_results()

    def _refresh_results(self):
        if not hasattr(self, "result_table"):
            return
        snapshot_id = self.snapshot_combo.currentData()
        labels = {s.id: s.label() for s in storage.list_snapshots()}
        found = search.search(
            storage.get_devices(snapshot_id), self.query_edit.text(), snapshot_id
        )
        devices = search.visible_devices(found, self.search_all_check.isChecked())
        self.result_table.setRowCount(0)
        for row_index, device in enumerate(devices):
            self.result_table.insertRow(row_index)
            _table_row(
                self.result_table,
                row_index,
                [
                    device.name,
                    device.mac,
                    device.ip,
                    device.device_id,
                    labels.get(device.snapshot_id, ""),
                    "–",
                ],
            )
        self.result_table.resizeColumnsToContents()
        self.delete_button.setEnabled(snapshot_id is not None)
        if not storage.list_snapshots():
            self.result_count.setText(
                "Noch keine Snapshots – oben scannen oder eine TinyTuya "
                "snapshot.json importieren."
            )
        elif not devices:
            self.result_count.setText("Keine Treffer – Suche oder Snapshot prüfen.")
        elif len(devices) != len(found):
            self.result_count.setText(
                f"{len(devices)} Tuya-Geräte · {len(found) - len(devices)} ohne "
                "Tuya-Daten ausgeblendet (Kästchen oben zeigt sie)"
            )
        else:
            self.result_count.setText(f"{len(devices)} Treffer")

    def _delete_snapshot(self):
        snapshot_id = self.snapshot_combo.currentData()
        if snapshot_id is None:
            return
        answer = QMessageBox.question(
            self,
            "TuyaScope",
            "Diesen Snapshot wirklich löschen?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            storage.delete_snapshot(int(snapshot_id))
            self._refresh_snapshots()

    # -------------------------------------------------------------- Theme

    def _apply_theme(self, dark: bool):
        app = QApplication.instance()
        if app is not None:
            app.setStyleSheet(theme.DARK if dark else theme.LIGHT)
        if hasattr(self, "_dark_action"):
            self._dark_action.setChecked(dark)
        self._settings.setValue("dark", dark)

    def _toggle_theme(self, checked: bool):
        self._apply_theme(checked)

    def _toggle_scan_log(self, checked: bool):
        if hasattr(self, "scan_log"):
            self.scan_log.setVisible(checked)


def main() -> int:
    app = QApplication.instance() or QApplication([])
    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
