"""Import bestehender TinyTuya-Dateien (snapshot.json / devices.json).

Wer mit dem TinyTuya-CLI schon gescannt hat, kann seine Results direkt als
Snapshot in TuyaScope übernehmen. Eine ``devices.json`` im selben Verzeichnis
wird automatisch herangezogen, um Namen/MACs zu vervollständigen – Local Keys
wandern bewusst **nicht** in den Snapshot.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from .search import norm_mac


def _row(data: dict, origin: str) -> dict | None:
    device_id = str(data.get("id") or data.get("gwId") or "")
    mac = str(data.get("mac") or "")
    name = str(data.get("name") or "")
    ip = str(data.get("ip") or "")
    if not (device_id or mac or ip or name):
        return None
    return {
        "name": name,
        "device_id": device_id,
        "mac": mac,
        "ip": ip,
        "version": str(data.get("ver") or data.get("version") or ""),
        "origin": str(data.get("origin") or origin),
        "product_key": str(data.get("productKey") or ""),
    }


def _index(rows: Iterable[dict]) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for row in rows:
        if row.get("device_id"):
            result[row["device_id"]] = row
        mac = norm_mac(row.get("mac", ""))
        if mac:
            result[mac] = row
    return result


def parse_snapshot(data: dict) -> list[dict]:
    """TinyTuya-snapshot.json → Gerätezeilen."""
    rows = []
    for item in data.get("devices", []):
        if isinstance(item, dict):
            row = _row(item, "import")
            if row:
                rows.append(row)
    return rows


def parse_devices(data: list) -> list[dict]:
    """TinyTuya-devices.json (Cloud-Liste) → Gerätezeilen."""
    rows = []
    for item in data:
        if isinstance(item, dict):
            row = _row(item, "cloud")
            if row:
                rows.append(row)
    return rows


def merge(rows: list[dict], extra: list[dict]) -> list[dict]:
    """Fehlende Namen/MACs/IPs aus einer zweiten Liste ergänzen."""
    lookup = _index(extra)
    for row in rows:
        candidates = []
        if row.get("device_id"):
            candidates.append(lookup.get(row["device_id"]))
        mac = norm_mac(row.get("mac", ""))
        if mac:
            candidates.append(lookup.get(mac))
        for source in candidates:
            if not source:
                continue
            for field in ("name", "mac", "ip", "version", "product_key"):
                value = source.get(field)
                if not value:
                    continue
                # Broadcasts liefern oft nur eine kurze MAC – die vollständige
                # aus der Cloud-Liste gewinnt.
                if field == "mac" and len(str(value)) > len(str(row.get(field) or "")):
                    row[field] = value
                elif not row.get(field):
                    row[field] = value
    return rows


def import_file(path: Path) -> list[dict]:
    """snapshot.json einlesen und ggf. devices.json daneben mergen."""
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("Keine gültige snapshot.json (Objekt mit 'devices' erwartet).")
    rows = parse_snapshot(payload)
    if not rows:
        raise ValueError("In der Datei wurden keine Geräte gefunden.")

    sibling = Path(path).with_name("devices.json")
    if sibling.exists():
        try:
            cloud = json.loads(sibling.read_text(encoding="utf-8"))
            if isinstance(cloud, list):
                rows = merge(rows, parse_devices(cloud))
        except (OSError, ValueError):
            pass  # optionale Datei – Import nicht abbrechen
    return rows
