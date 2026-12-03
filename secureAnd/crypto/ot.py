"""RSA-blinding 1-out-of-2 OT for one-bit messages.

This is the semi-honest RSA blinding construction described in Yale CPSC 467
Lecture 23 (adapted from David Wagner's Berkeley CS276 notes). It uses
PyCryptodome for RSA key generation and raw RSA operations.
"""
from __future__ import annotations

import hashlib
import math
import secrets
from typing import Protocol

from .public_key import (
    generate_rsa_keypair,
    modular_inverse,
    rsa_decrypt_integer,
    rsa_encrypt_integer,
)


class Channel(Protocol):
    def send(self, obj: dict) -> None: ...
    def recv(self) -> dict: ...


def _key_bit(key_material: int, modulus_bytes: int) -> int:
    encoded = key_material.to_bytes(modulus_bytes, "big")
    return hashlib.sha256(b"RSA-blind-OT-v1" + encoded).digest()[0] & 1


def _random_unit(modulus: int) -> int:
    while True:
        value = secrets.randbelow(modulus - 1) + 1
        if math.gcd(value, modulus) == 1:
            return value


def send_bits(channel: Channel, messages: tuple[int, int], *, key_bits: int = 2048) -> None:
    """Sender transmits two bits; receiver obtains only its chosen one."""
    if any(bit not in (0, 1) for bit in messages):
        raise ValueError("OT messages must be bits")
    rsa_key = generate_rsa_keypair(key_bits)
    n, e = rsa_key.n, rsa_key.e
    k0, k1 = _random_unit(n), _random_unit(n)
    y0, y1 = rsa_encrypt_integer(n, e, k0), rsa_encrypt_integer(n, e, k1)
    size = (n.bit_length() + 7) // 8
    c0 = messages[0] ^ _key_bit(k0, size)
    c1 = messages[1] ^ _key_bit(k1, size)
    channel.send({"type": "rsa_ot_offer", "n": hex(n), "e": e,
                  "y0": hex(y0), "y1": hex(y1), "c0": c0, "c1": c1})
    print(f"RSA OT: sent {key_bits}-bit public offer (private key stays local)", flush=True)
    request = channel.recv()
    if request.get("type") != "rsa_ot_blinded_key":
        raise ValueError("unexpected RSA OT request")
    blinded = int(request["value"], 16)
    if not 0 <= blinded < n:
        raise ValueError("blinded key is outside RSA modulus")
    # RSA private operation occurs on a randomly blinded encryption of the
    # receiver's selected key. Sender cannot identify which y_i was selected.
    decrypted_blinded = rsa_decrypt_integer(rsa_key, blinded)
    channel.send({"type": "rsa_ot_blind_response", "value": hex(decrypted_blinded)})
    print("RSA OT: returned blinded-key response", flush=True)


def receive_bit(channel: Channel, choice: int) -> int:
    """Receiver chooses one branch and unmasks its one-bit OT payload."""
    if choice not in (0, 1):
        raise ValueError("OT choice must be a bit")
    offer = channel.recv()
    if offer.get("type") != "rsa_ot_offer":
        raise ValueError("unexpected RSA OT offer")
    n, e = int(offer["n"], 16), int(offer["e"])
    print("RSA OT: received offer; sending blinded selection", flush=True)
    selected_encryption = int(offer[f"y{choice}"], 16)
    r = _random_unit(n)
    blinded = selected_encryption * rsa_encrypt_integer(n, e, r) % n
    channel.send({"type": "rsa_ot_blinded_key", "value": hex(blinded)})
    response = channel.recv()
    if response.get("type") != "rsa_ot_blind_response":
        raise ValueError("unexpected RSA OT response")
    decrypted_blinded = int(response["value"], 16)
    key_material = decrypted_blinded * modular_inverse(r, n) % n
    print("RSA OT: unblinded selected key locally", flush=True)
    size = (n.bit_length() + 7) // 8
    message = int(offer[f"c{choice}"]) ^ _key_bit(key_material, size)
    if message not in (0, 1):
        raise ValueError("OT decryption produced invalid bit")
    return message
