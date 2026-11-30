"""Lokale Speicherung: SQLite für Snapshots, JSON (0600) für Zugangsdaten.

Das Datenverzeichnis lässt sich über TUYASCOPE_DATA_DIR überschreiben – das
wird von check.py genutzt, damit Tests nie echte Nutzerdaten antasten.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

from .models import DeviceRow, Snapshot


def data_dir() -> Path:
    env = os.environ.get("TUYASCOPE_DATA_DIR")
    if env:
        return Path(env).expanduser()
    xdg = os.environ.get("XDG_DATA_HOME")
    if xdg:
        return Path(xdg).expanduser() / "TuyaScope"
    return Path.home() / ".local" / "share" / "TuyaScope"


def db_path() -> Path:
    return data_dir() / "tuyascope.db"


def credentials_path() -> Path:
    return data_dir() / "tuya.json"


def init_db() -> None:
    data_dir().mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path()) as con:
        con.execute("PRAGMA foreign_keys = ON")
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS snapshots (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT NOT NULL,
                mode       TEXT NOT NULL,
                subnet     TEXT NOT NULL DEFAULT '',
                note       TEXT NOT NULL DEFAULT ''
            );
            CREATE TABLE IF NOT EXISTS devices (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                snapshot_id INTEGER NOT NULL,
                name        TEXT NOT NULL DEFAULT '',
                device_id   TEXT NOT NULL DEFAULT '',
                mac         TEXT NOT NULL DEFAULT '',
                ip          TEXT NOT NULL DEFAULT '',
                version     TEXT NOT NULL DEFAULT '',
                origin      TEXT NOT NULL DEFAULT '',
                product_key TEXT NOT NULL DEFAULT '',
                FOREIGN KEY (snapshot_id) REFERENCES snapshots(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_devices_snapshot ON devices(snapshot_id);
            CREATE INDEX IF NOT EXISTS idx_devices_mac ON devices(mac);
            CREATE INDEX IF NOT EXISTS idx_devices_ip ON devices(ip);
            """
        )


def save_snapshot(
    devices: Iterable[dict], mode: str, subnet: str = "", note: str = ""
) -> int:
    """Speichert eine Geräteliste als neuen Snapshot und liefert seine ID."""
    init_db()
    created = datetime.now().isoformat(timespec="seconds")
    with sqlite3.connect(db_path()) as con:
        cur = con.execute(
            "INSERT INTO snapshots (created_at, mode, subnet, note) VALUES (?, ?, ?, ?)",
            (created, mode, subnet, note),
        )
        snapshot_id = int(cur.lastrowid)
        rows = [
            (
                snapshot_id,
                str(d.get("name") or ""),
                str(d.get("device_id") or ""),
                str(d.get("mac") or ""),
                str(d.get("ip") or ""),
                str(d.get("version") or ""),
                str(d.get("origin") or ""),
                str(d.get("product_key") or ""),
            )
            for d in devices
        ]
        con.executemany(
            """INSERT INTO devices
               (snapshot_id, name, device_id, mac, ip, version, origin, product_key)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            rows,
        )
    return snapshot_id


def list_snapshots() -> list[Snapshot]:
    init_db()
    with sqlite3.connect(db_path()) as con:
        rows = con.execute(
            """SELECT s.id, s.created_at, s.mode, s.subnet, s.note,
                      COUNT(d.id) AS device_count
               FROM snapshots s LEFT JOIN devices d ON d.snapshot_id = s.id
               GROUP BY s.id ORDER BY s.created_at DESC, s.id DESC"""
        ).fetchall()
    return [Snapshot(*row) for row in rows]


def get_devices(snapshot_id: Optional[int] = None) -> list[DeviceRow]:
    init_db()
    sql = """SELECT d.id, d.snapshot_id, d.name, d.device_id, d.mac, d.ip,
                    d.version, d.origin, d.product_key
             FROM devices d JOIN snapshots s ON s.id = d.snapshot_id"""
    params: tuple = ()
    if snapshot_id is not None:
        sql += " WHERE d.snapshot_id = ?"
        params = (snapshot_id,)
    sql += " ORDER BY s.created_at DESC, d.name COLLATE NOCASE"
    with sqlite3.connect(db_path()) as con:
        rows = con.execute(sql, params).fetchall()
    return [DeviceRow(*row) for row in rows]


def delete_snapshot(snapshot_id: int) -> None:
    init_db()
    with sqlite3.connect(db_path()) as con:
        con.execute("DELETE FROM snapshots WHERE id = ?", (snapshot_id,))


def load_credentials() -> dict:
    path = credentials_path()
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_credentials(data: dict) -> None:
    """Schreibt Zugangsdaten und Local Keys mit 0600."""
    path = credentials_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
    os.chmod(path, 0o600)


def load_tuyadevices() -> list[dict]:
    """Geräteliste im Format, das tinytuya für den Force-Scan erwartet."""
    devices = load_credentials().get("devices", [])
    return [d for d in devices if isinstance(d, dict) and d.get("id") and d.get("key")]


def load_cloud_devices() -> list[dict]:
    """Alle Geräte aus der Cloud-Liste – inkl. Local Key für LocalTuya."""
    devices = load_credentials().get("devices", [])
    return [d for d in devices if isinstance(d, dict)]


def has_setup() -> bool:
    """Wurde der Wizard schon erfolgreich abgeschlossen?"""
    return bool(load_cloud_devices())


def update_credentials(**fields) -> dict:
    """Einzelne Felder ändern, Geräteliste dabei erhalten."""
    data = load_credentials()
    data.update(fields)
    save_credentials(data)
    return data


def import_devices_json(devices: list) -> int:
    """Local Keys/IPs aus einer TinyTuya devices.json übernehmen (nach ID mergen)."""
    creds = load_credentials()
    existing: dict[str, dict] = {}
    for item in creds.get("devices", []):
        if isinstance(item, dict) and item.get("id"):
            existing[item["id"]] = item
    for item in devices:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        merged = dict(existing.get(item["id"], {}))
        # Neue Geräte müssen ihre ID behalten – sonst fallen sie beim
        # Force-Scan (Filter auf id+key) und in der Key-Tabelle heraus.
        merged["id"] = item["id"]
        for field in ("name", "key", "mac", "ip", "last_ip", "version", "productKey"):
            if item.get(field):
                merged[field] = item[field]
        existing[item["id"]] = merged
    creds["devices"] = list(existing.values())
    save_credentials(creds)
    return len(existing)


def update_device_ips(rows: list[dict]) -> int:
    """IPs aus einem Scan in die Geräteliste der Zugangsdaten übernehmen.

    Gematcht wird nach Device ID, sonst nach normalisierter MAC. Bereits
    gespeicherte IPs werden nicht überschrieben.
    """
    from .search import norm_mac  # lokal, um den Importkreis kurz zu halten

    creds = load_credentials()
    devices = creds.get("devices", [])
    by_id: dict[str, str] = {}
    by_mac: dict[str, str] = {}
    for row in rows:
        ip = str(row.get("ip") or "")
        if not ip:
            continue
        if row.get("device_id"):
            by_id.setdefault(str(row["device_id"]), ip)
        mac = norm_mac(str(row.get("mac") or ""))
        if mac:
            by_mac.setdefault(mac, ip)

    changed = 0
    for device in devices:
        if not isinstance(device, dict) or device.get("ip"):
            continue
        ip = by_id.get(str(device.get("id") or "")) or by_mac.get(
            norm_mac(str(device.get("mac") or ""))
        )
        if ip:
            device["ip"] = ip
            changed += 1
    if changed:
        save_credentials(creds)
    return changed
