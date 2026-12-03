"""Launch P0 and P1 as independent local Python processes over TCP."""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPOSITORY_ROOT = ROOT.parent
# Support both `python secureAnd/run_demo.py` from the repository root and
# `python run_demo.py` while the current directory is secureAnd/.
if str(REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(REPOSITORY_ROOT))

from secureAnd.sharing.additive_sharing import reconstruct
from secureAnd.circuits.small_circuit import plaintext


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the two-process GMW AND demo")
    parser.add_argument("--a", type=int, choices=(0, 1), default=1)
    parser.add_argument("--b", type=int, choices=(0, 1), default=1)
    parser.add_argument("--c", type=int, choices=(0, 1), default=1)
    parser.add_argument("--port", type=int, default=39431)
    args = parser.parse_args()
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPOSITORY_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    common = ["--port", str(args.port)]
    processes = [
        subprocess.Popen(
            [sys.executable, "-m", "secureAnd.parties.party0", *common,
             "--a", str(args.a)], cwd=REPOSITORY_ROOT, env=env,
             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1),
        subprocess.Popen(
            [sys.executable, "-m", "secureAnd.parties.party1", *common,
             "--b", str(args.b), "--c", str(args.c)], cwd=REPOSITORY_ROOT, env=env,
             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1),
    ]
    output_lines: list[str] = []

    def relay(proc: subprocess.Popen[str]) -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            print(line, end="", flush=True)
            output_lines.append(line)

    relays = [threading.Thread(target=relay, args=(proc,), daemon=True) for proc in processes]
    for thread in relays:
        thread.start()
    codes = [proc.wait() for proc in processes]
    for thread in relays:
        thread.join()
    if any(codes):
        raise SystemExit(f"Party process failed: exit codes {codes}")
    result = {}
    for line in output_lines:
        if line.startswith("RESULT "):
            key, value = line.strip().split()[1].split("=")
            result[key] = int(value)
    if set(result) != {"z0", "z1"}:
        raise SystemExit("Missing party output share")
    output = reconstruct(result["z0"], result["z1"])
    expected = plaintext(args.a, args.b, args.c)
    print(f"Controller reconstructed final output: {output}")
    print(f"Plaintext check: {expected}")
    if output != expected:
        raise SystemExit("Correctness check failed")


if __name__ == "__main__":
    main()
