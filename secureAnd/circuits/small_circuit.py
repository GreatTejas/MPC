"""f(a,b,c) = (a AND b) XOR c, preserving output shares."""
from ..protocols.gmw import gmw_and, local_xor


def evaluate_party(channel, a_share: int, b_share: int, c_share: int) -> int:
    and_share = gmw_and(channel, a_share, b_share)
    return local_xor(and_share, c_share)


def plaintext(a: int, b: int, c: int) -> int:
    if any(v not in (0, 1) for v in (a, b, c)):
        raise ValueError("inputs must be bits")
    return (a & b) ^ c
