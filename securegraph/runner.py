"""Generate shares, launch three terminal processes, validate shuffles, export."""
from __future__ import annotations

import argparse
import json
import os
import platform
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from .graph import generate_graph_table
from .shares import save_manifest, split_table, write_party_share

ROOT = Path(__file__).resolve().parents[1]


def free_ports() -> dict[str, list]:
    result = {}
    for party in (1, 2, 3):
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.bind(("127.0.0.1", 0))
        result[str(party)] = ["127.0.0.1", sock.getsockname()[1]]
        sock.close()
    return result


def _sorted_rows(table: np.ndarray) -> np.ndarray:
    keys = tuple(table[:, index] for index in reversed(range(table.shape[1])))
    return table[np.lexsort(keys)]


def check_output(reference_path: Path, output_dir: Path, elements: int, protocol: str) -> dict:
    with np.load(reference_path, allow_pickle=False) as reference:
        base = reference["table"].copy()
    local = [np.load(output_dir / f"party{party}.npz", allow_pickle=False) for party in (1, 2, 3)]
    labels = (("A", "B"), ("B", "C"), ("C", "A"))
    reps = {label: local[i][label] for i, pair in enumerate(labels) for label in pair}
    replicated = all(np.array_equal(local[i][label], local[j][label])
                     for label, (i, j) in (("A", (0, 2)), ("B", (0, 1)), ("C", (1, 2))))
    opened = np.bitwise_xor(np.bitwise_xor(reps["A"], reps["B"]), reps["C"])
    same_rows = np.array_equal(_sorted_rows(base), _sorted_rows(opened))
    non_identity = not np.array_equal(base, opened)
    for archive in local:
        archive.close()
    return {
        "replicated_invariant": bool(replicated),
        "same_multiset": bool(same_rows),
        "non_identity_order": bool(non_identity),
        "correct": bool(replicated and same_rows),
        "elements": elements,
        "protocol": protocol,
    }


def make_run(args: argparse.Namespace) -> tuple[Path, Path]:
    run_dir = ROOT / "results" / datetime.now().strftime("run_%Y%m%d_%H%M%S_%f")
    input_root = run_dir / "inputs"
    reference_root = run_dir / "harness_reference"
    output_root = run_dir / "party_outputs"
    report_dir = run_dir / "party_reports"
    input_root.mkdir(parents=True)
    reference_root.mkdir()
    output_root.mkdir(parents=True)
    report_dir.mkdir(parents=True)
    cases = []
    serial = 0
    for elements in args.sizes:
        for repetition in range(args.repetitions):
            serial += 1
            case_id = f"n{elements}_rep{repetition + 1}"
            case_in = input_root / case_id
            case_out = output_root / case_id
            case_in.mkdir()
            case_out.mkdir()
            table, _graph = generate_graph_table(elements, args.max_degree, args.seed + serial, args.source)
            a, b, c = split_table(table)
            for party in (1, 2, 3):
                write_party_share(case_in, party, a, b, c)
            np.savez_compressed(reference_root / f"{case_id}.npz", table=table)
            cases.append({
                "case_id": case_id,
                "elements": elements,
                "repetition": repetition + 1,
                "shape": list(table.shape),
                "rows": elements,
                "input_dir": str(case_in),
                "output_dir": str(case_out),
                "seed": args.seed + serial,
            })
    manifest = {
        "peers": free_ports(),
        "cases": cases,
        "report_dir": str(report_dir),
        "max_degree": args.max_degree,
        "node_fraction": 0.2,
        "mode": "shuffle",
        "environment": {
            "platform": platform.platform(),
            "processor": platform.processor(),
            "logical_cpus": os.cpu_count(),
            "python": sys.version.split()[0],
        },
    }
    manifest_path = run_dir / "manifest.json"
    save_manifest(manifest_path, manifest)
    return run_dir, manifest_path


def launch_parties(manifest_path: Path, run_dir: Path, timeout: float) -> list[dict]:
    script = ROOT / "run_party.ps1"
    procs = []
    for party in (1, 2, 3):
        cmd = [
            "powershell.exe", "-NoExit", "-ExecutionPolicy", "Bypass", "-File", str(script),
            "-Party", str(party), "-Manifest", str(manifest_path),
        ]
        procs.append(subprocess.Popen(cmd, cwd=ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE))
    report_dir = run_dir / "party_reports"
    expected = [report_dir / f"party{party}.json" for party in (1, 2, 3)]
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        errors = list(report_dir.glob("party*.error"))
        if errors:
            raise RuntimeError(errors[0].read_text(encoding="utf-8"))
        if all(path.exists() for path in expected):
            return [json.loads(path.read_text(encoding="utf-8")) for path in expected]
        time.sleep(0.25)
    raise TimeoutError("party processes did not finish before timeout")


def collect(run_dir: Path, manifest_path: Path, reports: list[dict]) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    raw_rows = []
    checks = []
    case_reports = {r["party"]: {case["case_id"]: case for case in r["cases"]} for r in reports}
    for case in manifest["cases"]:
        for protocol, label in (("shuffle_3r6m", "3-round/6-message"), ("shuffle_2r4m", "2-round/4-message")):
            per_party = [case_reports[p][case["case_id"]]["protocols"][protocol] for p in (1, 2, 3)]
            total_messages = sum(x["communication"]["protocol_messages_sent"] for x in per_party)
            total_protocol_payload = sum(x["communication"]["protocol_payload_bytes_sent"] for x in per_party)
            total_wire = sum(x["communication"]["bytes_sent"] for x in per_party)
            max_end = max(x["end_to_end_seconds"] for x in per_party)
            total_compute = sum(x["compute_seconds"] for x in per_party)
            check = check_output(
                run_dir / "harness_reference" / f"{case['case_id']}.npz",
                Path(case["output_dir"]) / protocol,
                case["elements"], protocol,
            )
            checks.append({**check, "case_id": case["case_id"]})
            for party, result in enumerate(per_party, 1):
                comm = result["communication"]
                raw_rows.append({
                    "case_id": case["case_id"],
                    "elements": case["elements"],
                    "repetition": case["repetition"],
                    "protocol": protocol,
                    "protocol_label": label,
                    "party": party,
                    "rounds": result["rounds"],
                    "messages_sent_party": result["messages_sent"],
                    "messages_total": total_messages,
                    "payload_bytes_sent_party": result["payload_bytes_sent"],
                    "payload_bytes_total": total_protocol_payload,
                    "wire_bytes_sent_party": comm["bytes_sent"],
                    "wire_bytes_received_party": comm["bytes_received"],
                    "wire_bytes_total": total_wire,
                    "compute_seconds_party": result["compute_seconds"],
                    "end_to_end_seconds_party": result["end_to_end_seconds"],
                    "max_party_seconds_case": max_end,
                    "sum_party_compute_seconds_case": total_compute,
                    "permutation_seconds_party": result["profile"]["permutation_seconds"],
                    "masking_seconds_party": result["profile"]["masking_seconds"],
                    "permutation_apply_seconds_party": result["profile"]["permutation_apply_seconds"],
                    "xor_seconds_party": result["profile"]["xor_seconds"],
                    "replicated_invariant": check["replicated_invariant"],
                    "same_multiset": check["same_multiset"],
                    "non_identity_order": check["non_identity_order"],
                    "correct": check["correct"],
                })
    raw = pd.DataFrame(raw_rows)
    raw.to_csv(run_dir / "shuffle_raw.csv", index=False)
    pd.DataFrame(checks).to_csv(run_dir / "correctness.csv", index=False)
    summary = raw.drop_duplicates(["case_id", "protocol"]).groupby(["elements", "protocol"], as_index=False).agg(
        repetitions=("case_id", "nunique"),
        mean_wire_bytes=("wire_bytes_total", "mean"),
        std_wire_bytes=("wire_bytes_total", "std"),
        mean_payload_bytes=("payload_bytes_total", "mean"),
        std_payload_bytes=("payload_bytes_total", "std"),
        mean_messages=("messages_total", "mean"),
        mean_max_party_seconds=("max_party_seconds_case", "mean"),
        std_max_party_seconds=("max_party_seconds_case", "std"),
        mean_sum_computation_seconds=("sum_party_compute_seconds_case", "mean"),
        all_correct=("correct", "all"),
    )
    summary.to_csv(run_dir / "shuffle_summary.csv", index=False)
    party_summary = raw.groupby(["elements", "protocol", "party"], as_index=False).agg(
        repetitions=("case_id", "nunique"),
        mean_wire_bytes_sent=("wire_bytes_sent_party", "mean"),
        std_wire_bytes_sent=("wire_bytes_sent_party", "std"),
        mean_wire_bytes_received=("wire_bytes_received_party", "mean"),
        mean_compute_seconds=("compute_seconds_party", "mean"),
        std_compute_seconds=("compute_seconds_party", "std"),
        mean_permutation_seconds=("permutation_seconds_party", "mean"),
        mean_masking_seconds=("masking_seconds_party", "mean"),
        mean_permutation_apply_seconds=("permutation_apply_seconds_party", "mean"),
        mean_xor_seconds=("xor_seconds_party", "mean"),
    )
    party_summary.to_csv(run_dir / "party_summary.csv", index=False)
    prep_rows = []
    for report in reports:
        prep_rows.append({
            "party": report["party"],
            "seed_setup_seconds": report["seed_setup_seconds"],
            **report["preprocessing_communication"],
        })
    pd.DataFrame(prep_rows).to_csv(run_dir / "preprocessing.csv", index=False)
    _plot(raw, run_dir)
    if not raw["correct"].all():
        raise AssertionError("shuffle share or multiset correctness validation failed")
    print("\nConsolidated local laptop shuffle summary")
    print(summary.to_string(index=False))
    _write_report(run_dir, manifest, summary, party_summary)
    print(f"Results: {run_dir}")


def _write_report(run_dir: Path, manifest: dict, summary: pd.DataFrame, party_summary: pd.DataFrame) -> None:
    summary_table = summary.to_markdown(index=False, floatfmt=".4f")
    party_table = party_summary.to_markdown(index=False, floatfmt=".4f")
    content = f"""# Local laptop shuffle benchmark

Run directory: `{run_dir.name}`

Environment: {manifest['environment']['platform']}; processor `{manifest['environment']['processor']}`; logical CPUs {manifest['environment']['logical_cpus']}; Python {manifest['environment']['python']}.

Graph generator: exactly 20% node tuples and 80% directed edge tuples; each record is three uint32 fields (12 bytes). Maximum outdegree cap: {manifest['max_degree']}. Five independent graph/share repetitions were run for each size.

## Results

{summary_table}

The `wire_bytes_total` values are the sum of bytes actually submitted to TCP across all party processes, including the project's fixed-length message framing and small synchronization barrier. `payload_bytes_total` is the measured table payload only. TCP/IP headers and link-layer traffic are not available through Python's socket API and are not included. Standard deviations of byte and message counts are zero because message shapes are fixed by protocol and input size.

## Per-party means

{party_table}

## Correctness

The experiment controller checked that duplicate copies of each replicated share agree and that opening the three output shares yields exactly the input row multiset. It also records whether each output order is non-identity. No party process opens the graph. The controller is the trusted local test harness and retains the plaintext reference outside the party input directories.

## Scope

These are local single-laptop results, not a reproduction of the authors' hardware. This benchmark run covers both shuffle protocols only. Secure sorting, the secure logarithmic-depth scatter/gather circuits, BFS message passing, and BFS output comparison have not been implemented in this artifact; no plaintext substitute is reported as MPC.
"""
    (run_dir / "benchmark_report.md").write_text(content, encoding="utf-8")


def _plot(raw: pd.DataFrame, run_dir: Path) -> None:
    summary = raw.drop_duplicates(["case_id", "protocol"])
    for metric, title, filename in (
        ("wire_bytes_total", "Measured TCP bytes sent", "communication_scaling.png"),
        ("max_party_seconds_case", "Maximum party wall time", "computation_scaling.png"),
    ):
        fig, ax = plt.subplots(figsize=(8, 5))
        for protocol, group in summary.groupby("protocol"):
            agg = group.groupby("elements")[metric].mean()
            ax.plot(agg.index, agg.values, marker="o", label=protocol)
        ax.set_xlabel("Combined node and edge rows")
        ax.set_ylabel("Bytes" if metric == "wire_bytes_total" else "Seconds")
        ax.set_title(title)
        ax.grid(True, alpha=0.3)
        ax.legend()
        fig.tight_layout()
        fig.savefig(run_dir / filename, dpi=160)
        plt.close(fig)
    party = raw.drop_duplicates(["case_id", "protocol", "party"])
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    for protocol, group in party.groupby("protocol"):
        by_party = group.groupby("party")["wire_bytes_sent_party"].mean()
        axes[0].plot(by_party.index, by_party.values, marker="o", label=protocol)
        by_party = group.groupby("party")["compute_seconds_party"].mean()
        axes[1].plot(by_party.index, by_party.values, marker="o", label=protocol)
    axes[0].set_title("Sent TCP bytes by party")
    axes[0].set_ylabel("Bytes")
    axes[1].set_title("Local computation by party")
    axes[1].set_ylabel("Seconds")
    for ax in axes:
        ax.set_xlabel("Party")
        ax.set_xticks([1, 2, 3])
        ax.grid(True, alpha=0.3)
        ax.legend()
    fig.tight_layout()
    fig.savefig(run_dir / "party_breakdown.png", dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[10_000, 25_000, 50_000])
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--max-degree", type=int, default=32)
    parser.add_argument("--source", type=int, default=0)
    parser.add_argument("--seed", type=int, default=20261130)
    parser.add_argument("--timeout", type=float, default=7200)
    args = parser.parse_args()
    if args.repetitions < 1:
        parser.error("--repetitions must be >= 1")
    run_dir, manifest = make_run(args)
    print(f"Generated secret shares for {len(args.sizes) * args.repetitions} cases.")
    print("Launching three independent terminal processes over local TCP.")
    reports = launch_parties(manifest, run_dir, args.timeout)
    collect(run_dir, manifest, reports)


if __name__ == "__main__":
    main()
