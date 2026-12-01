"""Domain-separated pseudorandom material for the semi-honest protocols.

This module uses HMAC-SHA256 as a deterministic PRF and Fisher-Yates with
rejection sampling for unbiased row permutations. Seeds are established only
between the pair of parties that share them.
"""
from __future__ import annotations

import hashlib
import hmac


def prf_bytes(seed: bytes, domain: bytes | str, length: int) -> bytes:
    if isinstance(domain, str):
        domain = domain.encode("utf-8")
    if length < 0:
        raise ValueError("length must be non-negative")
    out = bytearray()
    counter = 0
    while len(out) < length:
        block = hmac.new(seed, b"SGAS-v1\0" + len(domain).to_bytes(4, "big") + domain + counter.to_bytes(8, "big"), hashlib.sha256).digest()
        out.extend(block)
        counter += 1
    return bytes(out[:length])


def permutation(seed: bytes, domain: bytes | str, n: int) -> list[int]:
    """Return a cryptographically pseudorandom permutation of ``range(n)``."""
    if n < 0:
        raise ValueError("n must be non-negative")
    if isinstance(domain, str):
        domain = domain.encode("utf-8")
    values = list(range(n))
    counter = 0
    pool = b""
    offset = 0

    def draw_below(bound: int) -> int:
        nonlocal counter, pool, offset
        if bound <= 1:
            return 0
        bits = bound.bit_length()
        nbytes = (bits + 7) // 8
        ceiling = 1 << (8 * nbytes)
        limit = ceiling - ceiling % bound
        while True:
            if offset + nbytes > len(pool):
                pool = prf_bytes(seed, b"perm\0" + domain + counter.to_bytes(8, "big"), 32)
                counter += 1
                offset = 0
            candidate = int.from_bytes(pool[offset:offset + nbytes], "big")
            offset += nbytes
            if candidate < limit:
                return candidate % bound

    for i in range(n - 1, 0, -1):
        j = draw_below(i + 1)
        values[i], values[j] = values[j], values[i]
    return values
