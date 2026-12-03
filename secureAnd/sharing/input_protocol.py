"""Owner-generated XOR input shares exchanged over the party TCP channel."""
from __future__ import annotations

import secrets


def _require_bit(value: int) -> int:
    if value not in (0, 1):
        raise ValueError("inputs must be bits")
    return value


def share_owned_inputs_party0(channel, a: int) -> tuple[int, int, int]:
    """P0 owns a; P1 owns b,c. Return P0's local (a0,b0,c0) shares."""
    a = _require_bit(a)
    a0 = secrets.randbits(1)
    channel.send({"type": "input_share_a", "share": a ^ a0})
    response = channel.recv()
    if response.get("type") != "input_shares_bc":
        raise ValueError("unexpected input-sharing message")
    b0, c0 = int(response["b0"]), int(response["c0"])
    return a0, _require_bit(b0), _require_bit(c0)


def share_owned_inputs_party1(channel, b: int, c: int) -> tuple[int, int, int]:
    """P1 owns b,c; return P1's local (a1,b1,c1) shares."""
    b, c = _require_bit(b), _require_bit(c)
    request = channel.recv()
    if request.get("type") != "input_share_a":
        raise ValueError("unexpected input-sharing message")
    a1 = _require_bit(int(request["share"]))
    b1, c1 = secrets.randbits(1), secrets.randbits(1)
    channel.send({"type": "input_shares_bc", "b0": b ^ b1, "c0": c ^ c1})
    return a1, b1, c1
