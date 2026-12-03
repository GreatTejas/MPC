"""Additive secret sharing over Z_2 (XOR sharing)."""
import secrets


def _bit(value: int) -> int:
    if value not in (0, 1):
        raise ValueError("expected a bit")
    return value


def share_bit(value: int) -> tuple[int, int]:
    value = _bit(value)
    first = secrets.randbits(1)
    return first, first ^ value


def reconstruct(x0: int, x1: int) -> int:
    return _bit(x0) ^ _bit(x1)
