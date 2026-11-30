"""Suche über Name, IP, MAC und Device ID – in einem oder allen Snapshots."""

from __future__ import annotations

from typing import Iterable, Optional

from .models import DeviceRow


def norm_mac(value: str) -> str:
    """MAC normalisieren: Trennzeichen entfernen, Kleinbuchstaben."""
    return "".join(ch for ch in (value or "").lower() if ch not in ":-. \t")


def matches(device: DeviceRow, query: str) -> bool:
    q = (query or "").strip().lower()
    if not q:
        return True
    fields = (device.name, device.ip, device.device_id, device.mac)
    if any(q in (field or "").lower() for field in fields):
        return True
    q_mac = norm_mac(q)
    return len(q_mac) >= 2 and q_mac in norm_mac(device.mac)


def search(
    devices: Iterable[DeviceRow], query: str = "", snapshot_id: Optional[int] = None
) -> list[DeviceRow]:
    return [
        device
        for device in devices
        if (snapshot_id is None or device.snapshot_id == snapshot_id)
        and matches(device, query)
    ]


def is_tuya_device(device: DeviceRow) -> bool:
    """Nur IPs ohne Namen, MAC und Device ID sind kein Tuya-Gerät."""
    return bool(device.name or device.mac or device.device_id)


def visible_devices(devices: Iterable[DeviceRow], show_all: bool = False) -> list[DeviceRow]:
    """Geräte ohne Tuya-Daten standardmäßig ausblenden (gespeichert bleiben sie)."""
    if show_all:
        return list(devices)
    return [device for device in devices if is_tuya_device(device)]


ORIGIN_LABELS = {
    "forcescan": "Force-Scan",
    "broadcast": "Broadcast",
    "cloud": "Cloud",
    "configured": "Konfiguriert",
    "import": "Import",
}


def origin_label(origin: str) -> str:
    """TinyTuya-Herkunft lesbar machen ('forcescan' → 'Force-Scan')."""
    if not origin:
        return "–"
    return ORIGIN_LABELS.get(origin.lower(), origin)
