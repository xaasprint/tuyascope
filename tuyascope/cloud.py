"""Cloud-Zugriff für den Wizard: Zugangsdaten prüfen und Geräteliste holen."""

from __future__ import annotations

from typing import Any


def _error_text(error: Any) -> str:
    if isinstance(error, dict):
        payload = error.get("Payload") or error.get("Error") or error.get("Err") or error
        return str(payload)
    return str(error)


def fetch_devices(
    api_key: str, api_secret: str, region: str, device_id: str
) -> list[dict]:
    """Holt alle registrierten Geräte aus der Tuya-Cloud.

    Wirft RuntimeError mit verständlicher Meldung, wenn Zugangsdaten,
    Region oder IoT-Core-Abo nicht passen.
    """
    import tinytuya

    cloud = tinytuya.Cloud(
        apiKey=api_key,
        apiSecret=api_secret,
        apiRegion=region,
        apiDeviceID=device_id,
    )
    if getattr(cloud, "error", None):
        raise RuntimeError(_error_text(cloud.error))

    devices = cloud.getdevices()
    if isinstance(devices, dict):
        raise RuntimeError(_error_text(devices))
    if not isinstance(devices, list):
        raise RuntimeError("Unerwartete Antwort der Tuya-Cloud (keine Geräteliste).")
    return devices
