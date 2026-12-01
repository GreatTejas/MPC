"""Online part of the additive-share Pi_Shuffle3 protocol.

Dense OPMs and the two permutation vectors are supplied as preprocessing
artifacts by the experiment controller. This module measures only the online
row/column reductions, vector transformations, and TCP exchanges.
"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import numpy as np

from .protocols import _array_bytes, _bytes_array
from .transport import TcpMesh

MODULUS_BITS = 32


@dataclass
class OPMResult:
    rounds: int
    messages_sent: int
    payload_bytes_sent: int
    online_seconds: float
    cpu_seconds: float
    profile: dict[str, float]


def _matrix_sums(matrix: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return column and row sums modulo 2^32."""
    columns = matrix.sum(axis=0, dtype=np.uint64).astype(np.uint32)
    rows = matrix.sum(axis=1, dtype=np.uint64).astype(np.uint32)
    return columns, rows


def _owner_prepare(matrix: np.ndarray, vector: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    a, b = _matrix_sums(matrix)
    return np.add(vector, a, dtype=np.uint32), np.subtract(np.uint32(0), b, dtype=np.uint32)


def _holder_apply(matrix_tilde: np.ndarray, permutation: np.ndarray, x_prime: np.ndarray) -> np.ndarray:
    rows = matrix_tilde.sum(axis=1, dtype=np.uint64).astype(np.uint32)
    columns = matrix_tilde.sum(axis=0, dtype=np.uint64).astype(np.uint32)
    delta = np.subtract(rows, columns[permutation], dtype=np.uint32)
    return np.add(x_prime[permutation], delta, dtype=np.uint32)


def _receive_both(mesh: TcpMesh, tag: int, left: int, right: int, shape: tuple[int, ...]):
    with ThreadPoolExecutor(max_workers=2) as pool:
        f_left = pool.submit(mesh.receive, left, tag)
        f_right = pool.submit(mesh.receive, right, tag)
        return _bytes_array(f_left.result(), shape), _bytes_array(f_right.result(), shape)


def shuffle3_party(
    party: int,
    shares: dict[str, np.ndarray],
    opm: dict[str, np.ndarray],
    mesh: TcpMesh,
    run_id: str,
) -> OPMResult:
    """Run two logical rounds of Pi_Shuffle3 on additive uint32 table shares.

    A table with three 32-bit fields is three vector lanes. Each lane has its
    own four independent OPM instances but uses the same pi1/pi2. Lane messages
    are batched into one TCP message per owner/holder pair and round.
    """
    del run_id  # Tags are fixed because the caller synchronizes between cases.
    n, width = next(iter(shares.values())).shape
    if width != 3:
        raise ValueError("the graph record encoder expects exactly three fields")
    pi1 = opm["pi1"].astype(np.intp, copy=False) if party == 1 else None
    pi2 = opm["pi2"].astype(np.intp, copy=False) if party == 2 else None
    if pi1 is not None and pi1.shape != (n,):
        raise ValueError("pi1 dimension does not match the table")
    if pi2 is not None and pi2.shape != (n,):
        raise ValueError("pi2 dimension does not match the table")
    profile = {"matrix_sum_seconds": 0.0, "punctured_sum_seconds": 0.0,
               "vector_transform_seconds": 0.0}
    messages_before = mesh.metrics.protocol_messages_sent
    bytes_before = mesh.metrics.protocol_payload_bytes_sent
    wall_start = time.perf_counter()
    cpu_start = time.process_time()

    # Round 1: Owners P2 and P3 send y+a and z+a in parallel to holder P1.
    if party == 2:
        message = np.empty_like(shares["y"])
        v2 = np.empty_like(shares["y"])
        t0 = time.perf_counter()
        for col in range(width):
            message[:, col], v2[:, col] = _owner_prepare(opm[f"M12_{col}"], shares["y"][:, col])
        profile["matrix_sum_seconds"] += time.perf_counter() - t0
        mesh.send(1, 3001, _array_bytes(message))
        shares["y"] = v2
    elif party == 3:
        message = np.empty_like(shares["z"])
        v3 = np.empty_like(shares["z"])
        t0 = time.perf_counter()
        for col in range(width):
            message[:, col], v3[:, col] = _owner_prepare(opm[f"M13_{col}"], shares["z"][:, col])
        profile["matrix_sum_seconds"] += time.perf_counter() - t0
        mesh.send(1, 3001, _array_bytes(message))
        shares["z"] = v3
    else:
        assert pi1 is not None
        m2, m3 = _receive_both(mesh, 3001, 2, 3, (n, width))
        u2 = np.empty_like(m2)
        u3 = np.empty_like(m3)
        t0 = time.perf_counter()
        for col in range(width):
            u2[:, col] = _holder_apply(opm[f"Mt12_{col}"], pi1, m2[:, col])
            u3[:, col] = _holder_apply(opm[f"Mt13_{col}"], pi1, m3[:, col])
        profile["punctured_sum_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        shares["x"] = np.add(np.add(shares["x"][pi1], u2, dtype=np.uint32), u3, dtype=np.uint32)
        profile["vector_transform_seconds"] += time.perf_counter() - t0

    # Round 2: Owners P1 and P3 send x1+a and z1+a' in parallel to holder P2.
    if party == 1:
        message = np.empty_like(shares["x"])
        v1 = np.empty_like(shares["x"])
        t0 = time.perf_counter()
        for col in range(width):
            message[:, col], v1[:, col] = _owner_prepare(opm[f"M21_{col}"], shares["x"][:, col])
        profile["matrix_sum_seconds"] += time.perf_counter() - t0
        mesh.send(2, 3002, _array_bytes(message))
        shares["x"] = v1
    elif party == 3:
        message = np.empty_like(shares["z"])
        v3 = np.empty_like(shares["z"])
        t0 = time.perf_counter()
        for col in range(width):
            message[:, col], v3[:, col] = _owner_prepare(opm[f"M23_{col}"], shares["z"][:, col])
        profile["matrix_sum_seconds"] += time.perf_counter() - t0
        mesh.send(2, 3002, _array_bytes(message))
        shares["z"] = v3
    else:
        assert pi2 is not None
        m1, m3 = _receive_both(mesh, 3002, 1, 3, (n, width))
        u1 = np.empty_like(m1)
        u3 = np.empty_like(m3)
        t0 = time.perf_counter()
        for col in range(width):
            u1[:, col] = _holder_apply(opm[f"Mt21_{col}"], pi2, m1[:, col])
            u3[:, col] = _holder_apply(opm[f"Mt23_{col}"], pi2, m3[:, col])
        profile["punctured_sum_seconds"] += time.perf_counter() - t0
        t0 = time.perf_counter()
        shares["y"] = np.add(np.add(shares["y"][pi2], u1, dtype=np.uint32), u3, dtype=np.uint32)
        profile["vector_transform_seconds"] += time.perf_counter() - t0

    return OPMResult(
        rounds=2,
        messages_sent=mesh.metrics.protocol_messages_sent - messages_before,
        payload_bytes_sent=mesh.metrics.protocol_payload_bytes_sent - bytes_before,
        online_seconds=time.perf_counter() - wall_start,
        cpu_seconds=time.process_time() - cpu_start,
        profile=profile,
    )
