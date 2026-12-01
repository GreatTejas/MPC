"""Fair same-table comparison of the two XOR shuffles and additive OPM shuffle."""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from .graph import generate_graph_table
from .opm_preprocessing import prepare_case_opms, split_additive, write_additive_shares
from .runner import ROOT, _plot, free_ports, launch_parties
from .shares import save_manifest, split_table, write_party_share


def make_run(args: argparse.Namespace) -> tuple[Path, Path]:
    run_dir = ROOT / "results" / datetime.now().strftime("compare_%Y%m%d_%H%M%S_%f")
    input_root = run_dir / "inputs"
    additive_root = run_dir / "additive_inputs"
    opm_root = run_dir / "opm_preprocessing"
    reference_root = run_dir / "harness_reference"
    output_root = run_dir / "party_outputs"
    report_dir = run_dir / "party_reports"
    for path in (input_root, additive_root, opm_root, reference_root, output_root, report_dir):
        path.mkdir(parents=True, exist_ok=True)
    cases = []
    prep_rows = []
    serial = 0
    for elements in args.sizes:
        for repetition in range(args.repetitions):
            serial += 1
            case_id = f"n{elements}_rep{repetition + 1}"
            case_in, case_add, case_opm, case_out = [root / case_id for root in (input_root, additive_root, opm_root, output_root)]
            for path in (case_in, case_add, case_opm, case_out):
                path.mkdir()
            table, _ = generate_graph_table(elements, args.max_degree, args.seed + serial)
            a, b, c = split_table(table)
            for party in (1, 2, 3):
                write_party_share(case_in, party, a, b, c)
            additive = split_additive(table)
            write_additive_shares(case_add, additive)
            opm_seconds, pi1, pi2 = prepare_case_opms(elements, case_opm)
            np.savez_compressed(reference_root / f"{case_id}.npz", table=table, pi1=pi1, pi2=pi2)
            opm_disk_bytes = sum(path.stat().st_size for path in case_opm.glob("*.npz"))
            prep_rows.append({
                "case_id": case_id,
                "elements": elements,
                "repetition": repetition + 1,
                "opm_instances": 12,
                "dense_matrix_arrays": 24,
                "opm_preprocessing_seconds_controller": opm_seconds,
                "opm_files_bytes": opm_disk_bytes,
            })
            cases.append({
                "case_id": case_id,
                "elements": elements,
                "repetition": repetition + 1,
                "shape": list(table.shape),
                "rows": elements,
                "input_dir": str(case_in),
                "additive_dir": str(case_add),
                "opm_dir": str(case_opm),
                "output_dir": str(case_out),
                "opm_preprocessing_seconds": opm_seconds,
            })
    pd.DataFrame(prep_rows).to_csv(run_dir / "opm_preprocessing.csv", index=False)
    manifest = {
        "peers": free_ports(),
        "cases": cases,
        "report_dir": str(report_dir),
        "max_degree": args.max_degree,
        "node_fraction": 0.2,
        "mode": "compare3",
        "environment": {
            "platform": __import__("platform").platform(),
            "processor": __import__("platform").processor(),
            "logical_cpus": __import__("os").cpu_count(),
            "python": __import__("sys").version.split()[0],
        },
    }
    manifest_path = run_dir / "manifest.json"
    save_manifest(manifest_path, manifest)
    return run_dir, manifest_path


def check_opm_output(reference: Path, output_dir: Path, elements: int) -> dict:
    with np.load(reference, allow_pickle=False) as data:
        table, pi1, pi2 = data["table"], data["pi1"], data["pi2"]
    expected = table[pi1][pi2]
    outputs = [np.load(output_dir / f"party{party}.npz", allow_pickle=False) for party in (1, 2, 3)]
    if [set(out.files) for out in outputs] != [{"x"}, {"y"}, {"z"}]:
        raise ValueError("additive shuffle output files do not match their party roles")
    opened = np.add(np.add(outputs[0]["x"], outputs[1]["y"], dtype=np.uint32), outputs[2]["z"], dtype=np.uint32)
    same = np.array_equal(opened, expected)
    non_identity = not np.array_equal(table, expected)
    for out in outputs:
        out.close()
    return {"correct": bool(same), "same_expected_permutation": bool(same),
            "non_identity_order": bool(non_identity), "elements": elements, "protocol": "shuffle_opm3"}


def collect(run_dir: Path, manifest_path: Path, reports: list[dict]) -> None:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    protocols = ("shuffle_3r6m", "shuffle_2r4m", "shuffle_opm3")
    report_cases = {r["party"]: {c["case_id"]: c for c in r["cases"]} for r in reports}
    raw_rows, checks = [], []
    opm_loading_rows = []
    for case in manifest["cases"]:
        ref = run_dir / "harness_reference" / f"{case['case_id']}.npz"
        for protocol in protocols:
            parties = [report_cases[p][case["case_id"]]["protocols"][protocol] for p in (1, 2, 3)]
            if protocol == "shuffle_opm3":
                check = check_opm_output(ref, Path(case["output_dir"]) / protocol, case["elements"])
            else:
                from .runner import check_output
                check = check_output(ref, Path(case["output_dir"]) / protocol, case["elements"], protocol)
            check["case_id"] = case["case_id"]
            checks.append(check)
            if protocol == "shuffle_opm3":
                for party, entry in enumerate(parties, 1):
                    opm_loading_rows.append({
                        "case_id": case["case_id"], "elements": case["elements"],
                        "repetition": case["repetition"], "party": party,
                        "opm_local_load_seconds": entry["opm_loading_seconds"],
                    })
            messages = sum(x["communication"]["protocol_messages_sent"] for x in parties)
            payload = sum(x["communication"]["protocol_payload_bytes_sent"] for x in parties)
            wire = sum(x["communication"]["bytes_sent"] for x in parties)
            max_wall = max(x["end_to_end_seconds"] for x in parties)
            total_cpu = sum(x["compute_seconds"] for x in parties)
            for party, entry in enumerate(parties, 1):
                comm = entry["communication"]
                profile = entry.get("profile", {})
                raw_rows.append({
                    "case_id": case["case_id"], "elements": case["elements"],
                    "repetition": case["repetition"], "protocol": protocol, "party": party,
                    "rounds": entry["rounds"], "messages_total": messages,
                    "messages_sent_party": entry["messages_sent"], "payload_bytes_total": payload,
                    "payload_bytes_sent_party": entry["payload_bytes_sent"],
                    "wire_bytes_total": wire, "wire_bytes_sent_party": comm["bytes_sent"],
                    "wire_bytes_received_party": comm["bytes_received"],
                    "compute_seconds_party": entry["compute_seconds"],
                    "end_to_end_seconds_party": entry["end_to_end_seconds"],
                    "max_party_seconds_case": max_wall,
                    "sum_party_compute_seconds_case": total_cpu,
                    "matrix_sum_seconds_party": profile.get("matrix_sum_seconds", 0.0),
                    "punctured_sum_seconds_party": profile.get("punctured_sum_seconds", 0.0),
                    "vector_transform_seconds_party": profile.get("vector_transform_seconds", 0.0),
                    "opm_local_load_seconds_party": entry.get("opm_loading_seconds", 0.0),
                    "correct": check["correct"],
                })
    raw = pd.DataFrame(raw_rows)
    raw.to_csv(run_dir / "three_protocol_raw.csv", index=False)
    pd.DataFrame(checks).to_csv(run_dir / "correctness.csv", index=False)
    pd.DataFrame(opm_loading_rows).to_csv(run_dir / "opm_party_preprocessing.csv", index=False)
    unique = raw.drop_duplicates(["case_id", "protocol"])
    summary = unique.groupby(["elements", "protocol"], as_index=False).agg(
        repetitions=("case_id", "nunique"),
        mean_wire_bytes=("wire_bytes_total", "mean"), std_wire_bytes=("wire_bytes_total", "std"),
        mean_payload_bytes=("payload_bytes_total", "mean"), std_payload_bytes=("payload_bytes_total", "std"),
        mean_messages=("messages_total", "mean"),
        mean_max_party_seconds=("max_party_seconds_case", "mean"),
        std_max_party_seconds=("max_party_seconds_case", "std"),
        mean_sum_computation_seconds=("sum_party_compute_seconds_case", "mean"),
        all_correct=("correct", "all"),
    )
    summary.to_csv(run_dir / "three_protocol_summary.csv", index=False)
    party_summary = raw.groupby(["elements", "protocol", "party"], as_index=False).agg(
        repetitions=("case_id", "nunique"),
        mean_wire_bytes_sent=("wire_bytes_sent_party", "mean"),
        mean_wire_bytes_received=("wire_bytes_received_party", "mean"),
        mean_compute_seconds=("compute_seconds_party", "mean"),
        std_compute_seconds=("compute_seconds_party", "std"),
        mean_matrix_sum_seconds=("matrix_sum_seconds_party", "mean"),
        mean_punctured_sum_seconds=("punctured_sum_seconds_party", "mean"),
        mean_opm_load_seconds=("opm_local_load_seconds_party", "mean"),
    )
    party_summary.to_csv(run_dir / "three_protocol_party.csv", index=False)
    _plot(raw, run_dir)
    if not raw["correct"].all():
        raise AssertionError("one or more shuffle protocols failed output validation")
    report = f"""# Three-protocol same-table comparison

Run: `{run_dir.name}`. Environment: {manifest['environment']['platform']}; {manifest['environment']['processor']}; {manifest['environment']['logical_cpus']} logical CPUs; Python {manifest['environment']['python']}.

Each repetition uses one generated graph table and runs all three protocols on that same table. The first two use replicated XOR sharing. Protocol 3 uses additive sharing in Z_(2^32); the controller prepares the OPM matrices and permutation vectors before the timed online phase.

Protocol 3 operates on the three uint32 tuple fields as parallel lanes. It therefore uses twelve OPM instances (four per lane) with the same pi1/pi2 within a lane set. The lanes are batched into one TCP payload per owner/holder message. Matrix generation, disk distribution, and party file loading are outside online timings and reported separately.

## Online metrics

{summary.to_markdown(index=False, floatfmt='.4f')}

TCP bytes are measured socket API bytes, including framing and protocol synchronization. Table payload bytes and per-party values are in the CSV files. IP and link-layer headers are excluded. Round counts are logical protocol rounds, not individual local send/receive calls.

## OPM preprocessing

`opm_preprocessing.csv` records controller generation time, number of dense matrices, and written bytes. `opm_party_preprocessing.csv` records local matrix loading time. OPM instances contain n-by-n matrices, so their setup and online row/column reductions scale quadratically; small sizes are used for the three-way comparison.

All output checks passed: replicated-share invariant and row multiset for the first two protocols; exact pi2(pi1(T)) reconstruction for the additive protocol. The experiment controller is trusted for input sharing and correctness verification and is not one of the three parties.
"""
    (run_dir / "three_protocol_report.md").write_text(report, encoding="utf-8")
    print(summary.to_string(index=False))
    print(f"Three-protocol results: {run_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=[128, 256, 512, 1024])
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--max-degree", type=int, default=32)
    parser.add_argument("--seed", type=int, default=20261201)
    parser.add_argument("--timeout", type=float, default=3600)
    args = parser.parse_args()
    if any(n < 8 for n in args.sizes):
        parser.error("OPM comparison sizes must be at least 8 rows")
    run_dir, manifest = make_run(args)
    print(f"Prepared OPM outputs for {len(args.sizes) * args.repetitions} cases (preprocessing excluded online).")
    reports = launch_parties(manifest, run_dir, args.timeout)
    collect(run_dir, manifest, reports)


if __name__ == "__main__":
    main()
