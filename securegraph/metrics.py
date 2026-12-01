"""Per-party network and computation counters."""
from __future__ import annotations

from dataclasses import dataclass, field
from threading import Lock


@dataclass
class Metrics:
    bytes_sent: int = 0
    bytes_received: int = 0
    messages_sent: int = 0
    messages_received: int = 0
    protocol_messages_sent: int = 0
    protocol_messages_received: int = 0
    protocol_payload_bytes_sent: int = 0
    protocol_payload_bytes_received: int = 0
    control_bytes_sent: int = 0
    control_bytes_received: int = 0
    _lock: Lock = field(default_factory=Lock, repr=False, compare=False)

    def record_send(self, wire_bytes: int, payload_bytes: int, protocol: bool) -> None:
        with self._lock:
            self.bytes_sent += wire_bytes
            self.messages_sent += 1
            if protocol:
                self.protocol_messages_sent += 1
                self.protocol_payload_bytes_sent += payload_bytes
            else:
                self.control_bytes_sent += wire_bytes

    def record_receive(self, wire_bytes: int, payload_bytes: int, protocol: bool) -> None:
        with self._lock:
            self.bytes_received += wire_bytes
            self.messages_received += 1
            if protocol:
                self.protocol_messages_received += 1
                self.protocol_payload_bytes_received += payload_bytes
            else:
                self.control_bytes_received += wire_bytes

    def snapshot(self) -> dict:
        fields = (
            "bytes_sent", "bytes_received", "messages_sent", "messages_received",
            "protocol_messages_sent", "protocol_messages_received",
            "protocol_payload_bytes_sent", "protocol_payload_bytes_received",
            "control_bytes_sent", "control_bytes_received",
        )
        with self._lock:
            return {name: getattr(self, name) for name in fields}
