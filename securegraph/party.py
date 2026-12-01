"""Party process entry point. A process only loads its own two local shares."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from .metrics import Metrics
from .opm_preprocessing import load_additive, load_opm
from .opm_shuffle import shuffle3_party
from .protocols import (
    establish_pair_seeds,
    shuffle_three_round,
    shuffle_two_round,
    synchronization_barrier,
)
from .shares import load_local_shares
from .transport import TcpMesh


def _delta(now: dict, before: dict) -> dict:
    return {key: now[key] - before[key] for key in now}


def _save_shares(path: Path, party: int, shares: dict[str, np.ndarray]) -> None:
    path.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path / f"party{party}.npz", **shares)


def run(party: int, manifest_path: Path) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    peers = {int(k): (v[0], int(v[1])) for k, v in manifest["peers"].items()}
    metrics = Metrics()
    mesh = TcpMesh(party, peers, metrics)
    print(f"PARTY {party}\nConnecting to peer processes on TCP...", flush=True)
    mesh.connect()
    print(f"PARTY {party}: connected to both peers.", flush=True)
    preprocess_before = metrics.snapshot()
    seed_start = time.perf_counter()
    pair_seeds = establish_pair_seeds(party, mesh)
    seed_seconds = time.perf_counter() - seed_start
    preprocess = _delta(metrics.snapshot(), preprocess_before)
    print(f"PARTY {party}: pairwise seed setup complete ({seed_seconds:.3f}s).", flush=True)

    report = {
        "party": party,
        "python": __import__("sys").version.split()[0],
        "seed_setup_seconds": seed_seconds,
        "preprocessing_communication": preprocess,
        "cases": [],
    }
    for case_index, case in enumerate(manifest["cases"]):
        case_id = case["case_id"]
        local_path = Path(case["input_dir"]) / f"party{party}.npz"
        base = load_local_shares(local_path, party)
        rows = int(case["rows"])
        shape = tuple(int(x) for x in case["shape"])
        if next(iter(base.values())).shape != shape:
            raise ValueError(f"input share shape mismatch for {case_id}")
        case_report = {"case_id": case_id, "protocols": {}}

        for label, function, barrier_tag in (
            ("shuffle_3r6m", shuffle_three_round, 9000 + case_index * 10),
            ("shuffle_2r4m", shuffle_two_round, 9002 + case_index * 10),
        ):
            current = {name: value.copy() for name, value in base.items()}
            before = metrics.snapshot()
            started = time.perf_counter()
            result = function(party, current, pair_seeds, mesh, case_id)
            end_to_end = time.perf_counter() - started
            synchronization_barrier(party, mesh, barrier_tag)
            output_dir = Path(case["output_dir"]) / label
            _save_shares(output_dir, party, current)
            after = metrics.snapshot()
            case_report["protocols"][label] = {
                "rounds": result.rounds,
                "messages_sent": result.messages,
                "payload_bytes_sent": result.payload_bytes,
                "compute_seconds": result.compute_seconds,
                "end_to_end_seconds": end_to_end,
                "profile": result.profile,
                "communication": _delta(after, before),
            }
            print(
                f"PARTY {party}: {case_id} {label} complete; "
                f"sent {result.messages} protocol messages / {result.payload_bytes} payload bytes; "
                f"compute {result.compute_seconds:.3f}s.",
                flush=True,
            )
        if manifest.get("mode") == "compare3":
            pre_start = time.perf_counter()
            additive = load_additive(Path(case["additive_dir"]) / f"party{party}.npz", party)
            local_opm = load_opm(Path(case["opm_dir"]) / f"party{party}.npz", party)
            opm_load_seconds = time.perf_counter() - pre_start
            before = metrics.snapshot()
            result = shuffle3_party(party, additive, local_opm, mesh, case_id)
            synchronization_barrier(party, mesh, 9004 + case_index * 10)
            output_dir = Path(case["output_dir"]) / "shuffle_opm3"
            _save_shares(output_dir, party, additive)
            after = metrics.snapshot()
            case_report["protocols"]["shuffle_opm3"] = {
                "rounds": result.rounds,
                "messages_sent": result.messages_sent,
                "payload_bytes_sent": result.payload_bytes_sent,
                "compute_seconds": result.cpu_seconds,
                "end_to_end_seconds": result.online_seconds,
                "profile": result.profile,
                "communication": _delta(after, before),
                "opm_loading_seconds": opm_load_seconds,
                "opm_preprocessing_seconds": case["opm_preprocessing_seconds"],
            }
            print(
                f"PARTY {party}: {case_id} shuffle_opm3 complete; "
                f"sent {result.messages_sent} protocol messages / {result.payload_bytes_sent} payload bytes; "
                f"online {result.online_seconds:.3f}s.",
                flush=True,
            )
        report["cases"].append(case_report)
    report["total_communication"] = metrics.snapshot()
    report["execution_seconds"] = sum(
        entry["protocols"][name]["end_to_end_seconds"]
        for entry in report["cases"] for name in entry["protocols"]
    ) + seed_seconds
    report_path = Path(manifest["report_dir"]) / f"party{party}.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"PARTY {party}: finished all requested cases.", flush=True)
    mesh.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--party", type=int, choices=(1, 2, 3), required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    try:
        run(args.party, args.manifest)
    except BaseException as exc:
        try:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            error_path = Path(manifest["report_dir"]) / f"party{args.party}.error"
            error_path.parent.mkdir(parents=True, exist_ok=True)
            error_path.write_text(f"{type(exc).__name__}: {exc}", encoding="utf-8")
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
