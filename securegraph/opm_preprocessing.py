"""Trusted local generation of dense F_OPM outputs for benchmark setup only."""
from __future__ import annotations

import secrets
import time
from pathlib import Path

import numpy as np


def _uniform_u32(shape: tuple[int, ...]) -> np.ndarray:
    count = int(np.prod(shape))
    return np.frombuffer(secrets.token_bytes(4 * count), dtype="<u4").copy().reshape(shape)


def split_additive(table: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    x = _uniform_u32(table.shape)
    y = _uniform_u32(table.shape)
    z = np.subtract(np.subtract(table, x, dtype=np.uint32), y, dtype=np.uint32)
    return x, y, z


def prepare_case_opms(n: int, output_dir: Path) -> tuple[float, np.ndarray, np.ndarray]:
    """Generate the twelve independent OPMs for three table columns.

    Each of the three uint32 fields is one vector-valued Pi_Shuffle3 lane.
    Every lane has its own four F_OPM outputs, while all lanes share pi1/pi2.
    The controller writes each party only its prescribed matrix role.
    """
    started = time.perf_counter()
    party_data: dict[int, dict[str, np.ndarray]] = {1: {}, 2: {}, 3: {}}
    permutation_list1 = list(range(n))
    permutation_list2 = list(range(n))
    system_random = secrets.SystemRandom()
    system_random.shuffle(permutation_list1)
    system_random.shuffle(permutation_list2)
    pi1 = np.asarray(permutation_list1, dtype=np.int32)
    pi2 = np.asarray(permutation_list2, dtype=np.int32)
    party_data[1]["pi1"] = pi1
    party_data[2]["pi2"] = pi2
    row_idx = np.arange(n, dtype=np.intp)

    for col in range(3):
        for name, holder, owner, permutation in (
            ("12", 1, 2, pi1), ("13", 1, 3, pi1),
            ("21", 2, 1, pi2), ("23", 2, 3, pi2),
        ):
            matrix = _uniform_u32((n, n))
            punctured = matrix.copy()
            punctured[row_idx, permutation] = _uniform_u32((n,))
            party_data[owner][f"M{name}_{col}"] = matrix
            party_data[holder][f"Mt{name}_{col}"] = punctured
            del matrix, punctured

    output_dir.mkdir(parents=True, exist_ok=True)
    for party, arrays in party_data.items():
        np.savez(output_dir / f"party{party}.npz", **arrays)
    elapsed = time.perf_counter() - started
    return elapsed, pi1, pi2


def write_additive_shares(directory: Path, shares: tuple[np.ndarray, np.ndarray, np.ndarray]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for party, label in ((1, "x"), (2, "y"), (3, "z")):
        np.savez(directory / f"party{party}.npz", share=shares[party - 1])


def load_additive(path: Path, party: int) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as archive:
        if set(archive.files) != {"share"}:
            raise ValueError(f"party {party} additive file is malformed")
        label = {1: "x", 2: "y", 3: "z"}[party]
        return {label: archive["share"].astype(np.uint32, copy=False)}


def load_opm(path: Path, party: int) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key].copy() for key in archive.files}
