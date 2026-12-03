"""GMW XOR and OT-based AND gates for two semi-honest parties."""
from __future__ import annotations

import secrets
from typing import Protocol

from ..crypto.ot import receive_bit, send_bits


class Channel(Protocol):
    def send(self, obj: dict) -> None: ...
    def recv(self) -> dict: ...


class PartyChannel(Channel, Protocol):
    party_id: int


def local_xor(share_left: int, share_right: int) -> int:
    if share_left not in (0, 1) or share_right not in (0, 1):
        raise ValueError("shares must be bits")
    return share_left ^ share_right


def gmw_and(channel: PartyChannel, a_share: int, b_share: int) -> int:
    """Return this party's output share; neither party reconstructs the gate."""
    if channel.party_id == 0:
        a0, b0 = a_share, b_share
        r1 = secrets.randbits(1)
        print(f"PARTY 0: OT1 sender mask r1={r1}", flush=True)
        send_bits(channel, (r1, r1 ^ a0))
        cross10 = receive_bit(channel, b0)
        output_share = (a0 & b0) ^ r1 ^ cross10
        print(f"PARTY 0: AND output share c0={output_share}", flush=True)
        return output_share
    if channel.party_id == 1:
        a1, b1 = a_share, b_share
        cross01 = receive_bit(channel, b1)
        r2 = secrets.randbits(1)
        print(f"PARTY 1: OT2 sender mask r2={r2}", flush=True)
        send_bits(channel, (r2, r2 ^ a1))
        output_share = (a1 & b1) ^ cross01 ^ r2
        print(f"PARTY 1: AND output share c1={output_share}", flush=True)
        return output_share
    raise ValueError("party_id must be 0 or 1")
