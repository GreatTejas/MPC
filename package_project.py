"""Package source plus the latest validated shuffle CSVs and plots."""
from __future__ import annotations

from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
ARTIFACTS = (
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


def main() -> None:
    candidates = [path for path in (ROOT / "results").glob("run_*") if (path / "shuffle_summary.csv").exists()]
    if not candidates:
        raise SystemExit("No completed benchmark run found under results/.")
    latest = max(candidates, key=lambda path: path.stat().st_mtime)
    correctness = (latest / "correctness.csv").read_text(encoding="utf-8")
    if ",False," in correctness or correctness.count("True") < 30:
        raise SystemExit("Latest run does not contain all passing correctness records; refusing to package it.")
    destination = ROOT / "semi_honest_3pc_shuffle_project.zip"
    files = [ROOT / "README.md", ROOT / ".gitignore", ROOT / "requirements.txt", ROOT / "run.ps1",
             ROOT / "run_party.ps1", ROOT / "package_project.py"]
    files.extend(path for path in (ROOT / "securegraph").glob("*.py") if path.name != "__init__.pyc")
    with ZipFile(destination, "w", compression=ZIP_DEFLATED, compresslevel=6) as archive:
        for path in files:
            archive.write(path, Path("semi_honest_3pc_shuffle") / path.relative_to(ROOT))
        for name in ARTIFACTS:
            path = latest / name
            if not path.is_file():
                raise SystemExit(f"Required benchmark artifact missing: {path}")
            archive.write(path, Path("semi_honest_3pc_shuffle") / "results" / name)
    print(f"Created {destination} from {latest.name}")


if __name__ == "__main__":
    main()
