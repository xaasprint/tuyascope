"""Scan-Wrapper um TinyTuya.

- ``local``: Broadcast im eigenen Netz (keine Local Keys nötig)
- ``force``: aktiver Scan eines oder mehrerer Subnetze (braucht Local Keys
  aus ``devices.json`` sowie erreichbares TCP 6668 in den Zielnetzen)
"""

from __future__ import annotations

import contextlib
import io
import socket
from typing import Optional

from . import storage
from .models import DeviceRow

MODES = ("local", "force")

#: Ausgabe des letzten Scans (TinyTuya schreibt viel auf stdout) für die GUI.
LAST_LOG = ""


def local_subnet() -> str:
    """Vermutetes lokales /24-Netz (für den Hinweis bei Broadcast-Scans)."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        ip = sock.getsockname()[0]
    except OSError:
        return ""
    finally:
        sock.close()
    parts = ip.split(".")
    return f"{parts[0]}.{parts[1]}.{parts[2]}.0/24" if len(parts) == 4 else ""


def _rows_from_result(result: dict) -> list[DeviceRow]:
    rows: list[DeviceRow] = []
    for device in result.values():
        if not isinstance(device, dict):
            continue
        device_id = str(device.get("gwId") or device.get("id") or "")
        ip = str(device.get("ip") or "")
        mac = str(device.get("mac") or "")
        name = str(device.get("name") or "")
        if not (device_id or ip or mac or name):
            continue
        rows.append(
            DeviceRow(
                id=0,
                snapshot_id=0,
                name=name,
                device_id=device_id,
                mac=mac,
                ip=ip,
                version=str(device.get("version") or ""),
                origin=str(device.get("origin") or ""),
                product_key=str(device.get("productKey") or ""),
            )
        )
    rows.sort(key=lambda row: (row.ip, row.name))
    return rows


def scan(
    mode: str,
    subnet: str = "",
    seconds: int = 18,
    tuyadevices: Optional[list[dict]] = None,
) -> list[DeviceRow]:
    """Führt einen Scan aus und liefert DeviceRows (noch nicht gespeichert)."""
    if mode not in MODES:
        raise ValueError(f"Unbekannter Scan-Modus: {mode}")
    if mode == "force" and not (subnet or "").strip():
        raise ValueError("Für den Force-Scan bitte ein Subnetz angeben.")

    # TinyTuya exportiert `scanner` nicht als Paket-Attribut – explizit importieren.
    import tinytuya.scanner as tuya_scanner

    devices = (
        list(tuyadevices)
        if tuyadevices is not None
        else storage.load_tuyadevices()
    )
    networks = [part.strip() for part in subnet.split(",") if part.strip()]

    # verbose=True wie im CLI – nur in LAST_LOG gefangen, nicht auf der Konsole.
    # Dabei schreibt TinyTuya ein snapshot.json; wir zeigen es in unser Data-Dir
    # um, damit kein Checkout/CWD verschmutzt wird.
    storage.data_dir().mkdir(parents=True, exist_ok=True)
    tuya_scanner.SNAPSHOTFILE = str(storage.data_dir() / "scan-last.json")

    options = dict(
        verbose=True,
        scantime=int(seconds),
        color=False,
        poll=True,
        # Nach IP statt ID: Geräte ohne gwId würden bei byID=True alle auf
        # denselben leeren Key fallen und verloren gehen.
        byID=False,
        # Wie im CLI: auch beim Force-Scan Broadcasts mithören. Dort kommen
        # zusätzliche Geräte her, die nicht aktiv auf TCP 6668 antworten.
        discover=True,
        tuyadevices=devices,
        assume_yes=True,
        # Wie im CLI-Scan: auch gespeicherte IPs aus devices.json pollen.
        poll_configured=True,
    )
    if mode == "force":
        options["forcescan"] = networks or True

    global LAST_LOG
    capture = io.StringIO()
    with contextlib.redirect_stdout(capture):
        result = tuya_scanner.devices(**options)
    LAST_LOG = capture.getvalue()
    return _rows_from_result(result or {})
