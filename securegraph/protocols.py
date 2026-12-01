"""Party-local implementations of the paper's two semi-honest shuffles."""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

from .crypto import permutation
from .shares import random_table, SHARE_HOLDERS
from .transport import TcpMesh


def _component_for_pair(p: int, q: int) -> str:
    pair = frozenset((p, q))
    for component, holders in SHARE_HOLDERS.items():
        if frozenset(holders) == pair:
            return component
    raise ValueError("parties do not share a component")


def _component_between(p: int, q: int) -> str:
    return _component_for_pair(p, q)


def _array_bytes(array: np.ndarray) -> bytes:
    return np.ascontiguousarray(array, dtype="<u4").tobytes()


def _bytes_array(raw: bytes, shape: tuple[int, ...]) -> np.ndarray:
    expected = int(np.prod(shape)) * 4
    if len(raw) != expected:
        raise ValueError(f"bad table payload: got {len(raw)}, expected {expected}")
    return np.frombuffer(raw, dtype="<u4").copy().reshape(shape)


@dataclass
class ProtocolResult:
    name: str
    rounds: int
    messages: int
    payload_bytes: int
    compute_seconds: float
    profile: dict[str, float]


def shuffle_three_round(
    party: int,
    shares: dict[str, np.ndarray],
    pair_seeds: dict[tuple[int, int], bytes],
    mesh: TcpMesh,
    run_id: str,
) -> ProtocolResult:
    """Section 5.1: three sequential Shuffle-pair invocations.

    Every invocation uses the exact replicated-sharing transformation. Only
    the two parties sharing that invocation's permutation exchange the two
    masked table messages; the third party locally sets its two output shares
    from the pairwise PRF masks.
    """
    orders = ((1, 2, 3), (2, 3, 1), (3, 1, 2))
    cpu_start = time.process_time()
    profile = {"permutation_seconds": 0.0, "masking_seconds": 0.0,
               "permutation_apply_seconds": 0.0, "xor_seconds": 0.0}
    rounds = 0
    messages_before = mesh.metrics.protocol_messages_sent
    bytes_before = mesh.metrics.protocol_payload_bytes_sent
    for index, (p, q, k) in enumerate(orders):
        common = _component_for_pair(p, q)
        p_outer = _component_between(p, k)
        q_outer = _component_between(q, k)
        shape = next(iter(shares.values())).shape
        perm = None
        if party in (p, q):
            pairseed = pair_seeds[tuple(sorted((p, q)))]
            t0 = time.perf_counter()
            perm = permutation(pairseed, f"{run_id}:3r:perm:{index}", shape[0])
            profile["permutation_seconds"] += time.perf_counter() - t0
        pmask = None
        qmask = None
        if party in (p, k):
            pseed = pair_seeds[tuple(sorted((p, k)))]
            t0 = time.perf_counter()
            pmask = random_table(pseed, f"{run_id}:3r:mask:{index}:{p_outer}", shape)
            profile["masking_seconds"] += time.perf_counter() - t0
        if party in (q, k):
            qseed = pair_seeds[tuple(sorted((q, k)))]
            t0 = time.perf_counter()
            qmask = random_table(qseed, f"{run_id}:3r:mask:{index}:{q_outer}", shape)
            profile["masking_seconds"] += time.perf_counter() - t0
        tag = 1000 + index

        if party == k:
            shares[p_outer] = pmask
            shares[q_outer] = qmask
        elif party == p:
            assert perm is not None and pmask is not None
            t0 = time.perf_counter()
            outer = shares[p_outer][perm]
            shared = shares[common][perm]
            profile["permutation_apply_seconds"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            own = np.bitwise_xor(outer, pmask)
            profile["xor_seconds"] += time.perf_counter() - t0
            peer = _bytes_array(mesh.exchange(q, tag, _array_bytes(own)), shape)
            t0 = time.perf_counter()
            shares[common] = np.bitwise_xor(np.bitwise_xor(shared, own), peer)
            profile["xor_seconds"] += time.perf_counter() - t0
            shares[p_outer] = pmask
            rounds += 1
        elif party == q:
            assert perm is not None and qmask is not None
            t0 = time.perf_counter()
            outer = shares[q_outer][perm]
            shared = shares[common][perm]
            profile["permutation_apply_seconds"] += time.perf_counter() - t0
            t0 = time.perf_counter()
            own = np.bitwise_xor(outer, qmask)
            profile["xor_seconds"] += time.perf_counter() - t0
            peer = _bytes_array(mesh.exchange(p, tag, _array_bytes(own)), shape)
            t0 = time.perf_counter()
            shares[common] = np.bitwise_xor(np.bitwise_xor(shared, own), peer)
            profile["xor_seconds"] += time.perf_counter() - t0
            shares[q_outer] = qmask
            rounds += 1
    seconds = time.process_time() - cpu_start
    messages = mesh.metrics.protocol_messages_sent - messages_before
    payload = mesh.metrics.protocol_payload_bytes_sent - bytes_before
    # Each party participates in two of the three rounds. A global result
    # aggregates the messages/bytes from all parties and records all 3 rounds.
    return ProtocolResult("shuffle_3r6m", 3, messages, payload, seconds, profile)


def shuffle_two_round(
    party: int,
    shares: dict[str, np.ndarray],
    pair_seeds: dict[tuple[int, int], bytes],
    mesh: TcpMesh,
    run_id: str,
) -> ProtocolResult:
    """Section 5.2: two rounds and four masked intermediate messages."""
    cpu_start = time.process_time()
    profile = {"permutation_seconds": 0.0, "masking_seconds": 0.0,
               "permutation_apply_seconds": 0.0, "xor_seconds": 0.0}
    messages_before = mesh.metrics.protocol_messages_sent
    bytes_before = mesh.metrics.protocol_payload_bytes_sent
    shape = next(iter(shares.values())).shape
    if party == 1:
        s12, s31 = pair_seeds[(1, 2)], pair_seeds[(1, 3)]
        t0 = time.perf_counter()
        pi12 = permutation(s12, f"{run_id}:2r:pi12", shape[0])
        pi31 = permutation(s31, f"{run_id}:2r:pi31", shape[0])
        profile["permutation_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        z12 = random_table(s12, f"{run_id}:2r:Z12", shape)
        z31 = random_table(s31, f"{run_id}:2r:Z31", shape)
        b_tilde = random_table(s12, f"{run_id}:2r:Btilde", shape)
        a_tilde = random_table(s31, f"{run_id}:2r:Atilde", shape)
        profile["masking_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        x1 = np.bitwise_xor(np.bitwise_xor(shares["A"], shares["B"]), z12)
        profile["xor_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        x1 = x1[pi12]
        profile["permutation_apply_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        x2 = np.bitwise_xor(x1, z31)
        profile["xor_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        x2 = x2[pi31]
        profile["permutation_apply_seconds"] += time.perf_counter() - t0
        mesh.send(2, 2001, _array_bytes(x2))
        shares["A"], shares["B"] = a_tilde, b_tilde
    elif party == 2:
        s12, s23 = pair_seeds[(1, 2)], pair_seeds[(2, 3)]
        t0 = time.perf_counter()
        pi12 = permutation(s12, f"{run_id}:2r:pi12", shape[0])
        pi23 = permutation(s23, f"{run_id}:2r:pi23", shape[0])
        profile["permutation_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        z12 = random_table(s12, f"{run_id}:2r:Z12", shape)
        z23 = random_table(s23, f"{run_id}:2r:Z23", shape)
        b_tilde = random_table(s12, f"{run_id}:2r:Btilde", shape)
        profile["masking_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        y1 = np.bitwise_xor(shares["C"], z12)
        profile["xor_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        y1 = y1[pi12]
        profile["permutation_apply_seconds"] += time.perf_counter() - t0
        # This send is independent of S1's message and belongs to round 1.
        mesh.send(3, 2002, _array_bytes(y1))
        x2 = _bytes_array(mesh.receive(1, 2001), shape)
        t0 = time.perf_counter()
        x3 = np.bitwise_xor(x2, z23)[pi23]
        c1 = np.bitwise_xor(x3, b_tilde)
        profile["xor_seconds"] += time.perf_counter() - t0
        c2 = _bytes_array(mesh.exchange(3, 2003, _array_bytes(c1)), shape)
        t0 = time.perf_counter()
        shares["B"], shares["C"] = b_tilde, np.bitwise_xor(c1, c2)
        profile["xor_seconds"] += time.perf_counter() - t0
    else:
        s23, s31 = pair_seeds[(2, 3)], pair_seeds[(1, 3)]
        t0 = time.perf_counter()
        pi31 = permutation(s31, f"{run_id}:2r:pi31", shape[0])
        pi23 = permutation(s23, f"{run_id}:2r:pi23", shape[0])
        profile["permutation_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        z31 = random_table(s31, f"{run_id}:2r:Z31", shape)
        z23 = random_table(s23, f"{run_id}:2r:Z23", shape)
        a_tilde = random_table(s31, f"{run_id}:2r:Atilde", shape)
        profile["masking_seconds"] += time.perf_counter() - t0
        y1 = _bytes_array(mesh.receive(2, 2002), shape)
        t0 = time.perf_counter()
        y2 = np.bitwise_xor(y1, z31)
        profile["xor_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        y2 = y2[pi31]
        profile["permutation_apply_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        y3 = np.bitwise_xor(y2, z23)
        profile["xor_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        y3 = y3[pi23]
        profile["permutation_apply_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        c2 = np.bitwise_xor(y3, a_tilde)
        profile["xor_seconds"] += time.perf_counter() - t0
        c1 = _bytes_array(mesh.exchange(2, 2003, _array_bytes(c2)), shape)
        t0 = time.perf_counter()
        shares["C"], shares["A"] = np.bitwise_xor(c1, c2), a_tilde
        profile["xor_seconds"] += time.perf_counter() - t0

    seconds = time.process_time() - cpu_start
    messages = mesh.metrics.protocol_messages_sent - messages_before
    payload = mesh.metrics.protocol_payload_bytes_sent - bytes_before
    return ProtocolResult("shuffle_2r4m", 2, messages, payload, seconds, profile)


def establish_pair_seeds(party: int, mesh: TcpMesh) -> dict[tuple[int, int], bytes]:
    """Coin-toss pairwise seeds; a third party learns no pair's seed."""
    import hashlib
    import secrets

    seeds: dict[tuple[int, int], bytes] = {}
    for p, q in ((1, 2), (1, 3), (2, 3)):
        if party not in (p, q):
            continue
        own = secrets.token_bytes(32)
        other = mesh.exchange(q if party == p else p, 10 + p * 3 + q, own, protocol=False)
        material = own + other if party == p else other + own
        seeds[(p, q)] = hashlib.sha256(b"SGAS-pair-seed-v1\0" + material).digest()
    return seeds


def synchronization_barrier(party: int, mesh: TcpMesh, tag: int) -> None:
    """Control-only barrier between experiments (excluded from protocol counts)."""
    token = bytes([party])
    if party == 1:
        for peer in (2, 3):
            got = mesh.receive(peer, tag, protocol=False)
            if got != bytes([peer]):
                raise RuntimeError("barrier token mismatch")
        for peer in (2, 3):
            mesh.send(peer, tag + 1, b"go", protocol=False)
    else:
        mesh.send(1, tag, token, protocol=False)
        if mesh.receive(1, tag + 1, protocol=False) != b"go":
            raise RuntimeError("barrier release missing")
