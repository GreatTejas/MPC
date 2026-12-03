"""Length-prefixed JSON channel for the local demo."""
import json
import socket
import struct


class SocketChannel:
    def __init__(self, sock: socket.socket, party_id: int):
        self.sock = sock
        self.party_id = party_id

    def send(self, obj: dict) -> None:
        payload = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        self.sock.sendall(struct.pack("!I", len(payload)) + payload)

    def recv(self) -> dict:
        header = self._read_exact(4)
        length = struct.unpack("!I", header)[0]
        if length > 1_000_000:
            raise ValueError("oversized message")
        return json.loads(self._read_exact(length))

    def _read_exact(self, length: int) -> bytes:
        chunks = bytearray()
        while len(chunks) < length:
            chunk = self.sock.recv(length - len(chunks))
            if not chunk:
                raise ConnectionError("peer closed TCP connection")
            chunks.extend(chunk)
        return bytes(chunks)
