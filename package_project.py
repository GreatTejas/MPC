"""Package source plus the latest validated shuffle CSVs and plots."""
from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
SCALING_ARTIFACTS = (
    "shuffle_raw.csv",
    "shuffle_summary.csv",
    "party_summary.csv",
    "preprocessing.csv",
    "correctness.csv",
    "benchmark_report.md",
    "communication_scaling.png",
    "computation_scaling.png",
    "party_breakdown.png",
)
COMPARE_ARTIFACTS = (
    "three_protocol_raw.csv", "three_protocol_summary.csv", "three_protocol_party.csv",
    "opm_preprocessing.csv", "opm_party_preprocessing.csv", "correctness.csv", "three_protocol_report.md",
    "communication_scaling.png", "computation_scaling.png", "party_breakdown.png",
)


def main() -> None:
    candidates = [path for path in (ROOT / "results").glob("run_*") if (path / "shuffle_summary.csv").exists()]
    stable_run = ROOT / "results" / "run"
    if (stable_run / "shuffle_summary.csv").exists():
        candidates.append(stable_run)
    comparisons = [path for path in (ROOT / "results").glob("compare_*") if (path / "three_protocol_summary.csv").exists()]
    if not candidates or not comparisons:
        raise SystemExit("Need a completed two-shuffle scaling run and a completed three-protocol comparison.")
    latest = max(candidates, key=lambda path: path.stat().st_mtime)
    compare = max(comparisons, key=lambda path: path.stat().st_mtime)
    for run, expected in ((latest, "shuffle_raw.csv"), (compare, "three_protocol_raw.csv")):
        correctness = (run / "correctness.csv").read_text(encoding="utf-8")
        if ",False," in correctness or correctness.count("True") < 30:
            raise SystemExit(f"{run.name} has failing or incomplete correctness records; refusing to package it.")
    destination = ROOT / "semi_honest_3pc_shuffle_project.zip"
    files = [ROOT / "README.md", ROOT / ".gitignore", ROOT / "requirements.txt", ROOT / "run.ps1",
             ROOT / "run_compare.ps1", ROOT / "run_party.ps1", ROOT / "package_project.py"]
    files.extend(path for path in (ROOT / "securegraph").glob("*.py") if path.name != "__init__.pyc")
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, Path("semi_honest_3pc_shuffle") / path.relative_to(ROOT))
        for name in SCALING_ARTIFACTS:
            path = latest / name
            if not path.is_file():
                raise SystemExit(f"Required benchmark artifact missing: {path}")
            archive.write(path, Path("semi_honest_3pc_shuffle") / "results" / "two_protocol_scaling" / name)
        for name in COMPARE_ARTIFACTS:
            path = compare / name
            if not path.is_file():
                raise SystemExit(f"Required comparison artifact missing: {path}")
            archive.write(path, Path("semi_honest_3pc_shuffle") / "results" / "three_protocol_comparison" / name)
    print(f"Created {destination} from {latest.name} and {compare.name}")


if __name__ == "__main__":
    main()
