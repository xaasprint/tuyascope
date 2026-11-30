"""Datenmodelle für TuyaScope."""

from dataclasses import dataclass


@dataclass
class Snapshot:
    id: int
    created_at: str
    mode: str
    subnet: str
    note: str = ""
    device_count: int = 0

    def label(self) -> str:
        """Kurzbezeichnung für die Auswahl im Dropdown."""
        extra = f" · {self.subnet}" if self.subnet else ""
        return f"{self.created_at} · {self.mode}{extra} ({self.device_count})"


@dataclass
class DeviceRow:
    id: int
    snapshot_id: int
    name: str
    device_id: str
    mac: str
    ip: str
    version: str
    origin: str
    product_key: str = ""
