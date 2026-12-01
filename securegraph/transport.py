"""Full-mesh TCP transport for three local party processes."""
from __future__ import annotations

import socket
import struct
import threading
import time
from typing import Optional

from .metrics import Metrics

HEADER = struct.Struct("!II")  # tag, payload length
MAX_FRAME = 512 * 1024 * 1024


def recv_exact(sock: socket.socket, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        block = sock.recv(size - len(chunks))
        if not block:
            raise ConnectionError("peer closed TCP connection")
        chunks.extend(block)
    return bytes(chunks)


class TcpMesh:
    def __init__(self, party: int, peers: dict[int, tuple[str, int]], metrics: Metrics):
        self.party = party
        self.peers = peers
        self.metrics = metrics
        self.sockets: dict[int, socket.socket] = {}

    def connect(self, timeout: float = 60.0) -> None:
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(self.peers[self.party])
        listener.listen(2)
        listener.settimeout(timeout)
        # Identify accepted peers explicitly: simultaneous connects can arrive
        # in either order.
        accepted = 0
        expected = 3 - self.party
        while accepted < expected:
            conn, _ = listener.accept()
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.settimeout(None)
            header = recv_exact(conn, HEADER.size)
            tag, length = HEADER.unpack(header)
            if tag != 0 or length != 1:
                raise ConnectionError("invalid TCP mesh handshake")
            peer = recv_exact(conn, 1)[0]
            self.metrics.record_receive(HEADER.size + 1, 1, False)
            if peer <= self.party or peer > 3 or peer in self.sockets:
                raise ConnectionError(f"invalid mesh peer id {peer}")
            self.sockets[peer] = conn
            accepted += 1
        # Higher-numbered parties connect to all lower-numbered parties.
        for peer in range(1, self.party):
            address = self.peers[peer]
            deadline = time.monotonic() + timeout
            while True:
                try:
                    conn = socket.create_connection(address, timeout=1.0)
                    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                    conn.settimeout(None)
                    self.sockets[peer] = conn
                    frame = HEADER.pack(0, 1) + bytes([self.party])
                    conn.sendall(frame)
                    self.metrics.record_send(len(frame), 1, False)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.1)
        listener.close()

    def _send(self, peer: int, tag: int, payload: bytes, protocol: bool) -> None:
        frame = HEADER.pack(tag, len(payload)) + payload
        self.sockets[peer].sendall(frame)
        self.metrics.record_send(len(frame), len(payload), protocol)

    def _recv(self, peer: int, tag: int, protocol: bool) -> bytes:
        header = recv_exact(self.sockets[peer], HEADER.size)
        got_tag, length = HEADER.unpack(header)
        if got_tag != tag:
            raise RuntimeError(f"peer {peer} sent tag {got_tag}; expected {tag}")
        if length > MAX_FRAME:
            raise ValueError(f"refusing oversized frame: {length} bytes")
        payload = recv_exact(self.sockets[peer], length)
        self.metrics.record_receive(HEADER.size + length, length, protocol)
        return payload

    def exchange(self, peer: int, tag: int, payload: bytes, protocol: bool = True) -> bytes:
        """Simultaneous send/receive; the two directions are one protocol round."""
        error: list[BaseException] = []

        def sender() -> None:
            try:
                self._send(peer, tag, payload, protocol)
            except BaseException as exc:  # surfaced in caller thread
                error.append(exc)

        thread = threading.Thread(target=sender, daemon=True)
        thread.start()
        received = self._recv(peer, tag, protocol)
        thread.join()
        if error:
            raise error[0]
        return received

    def send(self, peer: int, tag: int, payload: bytes, protocol: bool = True) -> None:
        self._send(peer, tag, payload, protocol)

    def receive(self, peer: int, tag: int, protocol: bool = True) -> bytes:
        return self._recv(peer, tag, protocol)

    def close(self) -> None:
        for sock in self.sockets.values():
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()
