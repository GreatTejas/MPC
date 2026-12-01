"""Replicated XOR sharing helpers and compact graph-record encoding."""
from __future__ import annotations

import json
import secrets
from pathlib import Path

import numpy as np

SHARE_HOLDERS = {"A": (1, 3), "B": (1, 2), "C": (2, 3)}


def xor3(a: np.ndarray, b: np.ndarray, c: np.ndarray) -> np.ndarray:
    return np.bitwise_xor(np.bitwise_xor(a, b), c)


def split_table(table: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Split a uint32 table into independent-looking A,B,C XOR shares."""
    if table.dtype != np.uint32:
        table = np.asarray(table, dtype=np.uint32)
    # Shares are uniformly random even when graph generation is seeded.
    nbytes = int(np.prod(table.shape)) * 4
    a = np.frombuffer(secrets.token_bytes(nbytes), dtype="<u4").copy().reshape(table.shape)
    b = np.frombuffer(secrets.token_bytes(nbytes), dtype="<u4").copy().reshape(table.shape)
    c = np.bitwise_xor(np.bitwise_xor(table, a), b)
    return a, b, c


def write_party_share(directory: Path, party: int, a: np.ndarray, b: np.ndarray, c: np.ndarray) -> None:
    labels = {1: ("A", "B"), 2: ("B", "C"), 3: ("C", "A")}[party]
    values = {"A": a, "B": b, "C": c}
    directory.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(directory / f"party{party}.npz", **{k: values[k] for k in labels})


def save_manifest(path: Path, manifest: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")


def load_local_shares(path: Path, party: int) -> dict[str, np.ndarray]:
    expected = {1: {"A", "B"}, 2: {"B", "C"}, 3: {"C", "A"}}[party]
    with np.load(path, allow_pickle=False) as archive:
        if set(archive.files) != expected:
            raise ValueError(f"party {party} share file must contain only {sorted(expected)}")
        return {name: archive[name].astype(np.uint32, copy=False) for name in expected}


def random_table(seed: bytes, domain: str, shape: tuple[int, ...]) -> np.ndarray:
    """Expand a pairwise PRF seed to a uint32 mask table."""
    from .crypto import prf_bytes

    count = int(np.prod(shape))
    raw = prf_bytes(seed, domain, count * 4)
    return np.frombuffer(raw, dtype="<u4").copy().reshape(shape)
