# Semi-Honest 3PC Shuffle Benchmarks

This project implements and benchmarks the two semi-honest replicated-XOR
shuffle protocols from Araki et al., *Secure Graph Analysis at Scale* (CCS
2021). It launches three independent Python processes, one per party, and
exchanges protocol messages over TCP on the local laptop.

## Current scope

Implemented and exercised:

- Replicated binary sharing: `T = A XOR B XOR C`; Party 1 has `(A,B)`, Party 2
  has `(B,C)`, Party 3 has `(C,A)`.
- Section 5.1: three sequential `Shuffle-pair` calls, three logical protocol
  rounds, six table messages globally.
- Section 5.2: pairwise-seed permutations and masks, the `X`/`Y` transformations,
  two logical rounds, four table messages globally.
- Pairwise seed establishment, TCP byte/message counters, phase CPU timers,
  graph generation, output-share checks, raw CSVs, summaries, and plots.
- The benchmark controller verifies that duplicate replicated shares match
  and that opening output shares yields the same multiset of rows as the input.


## Setup

Python 3.11 or newer is required. The checked-in `requirements.txt` declares
NumPy, pandas, matplotlib, NetworkX, and tabulate. On Windows PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Launch

One command opens three separate PowerShell windows and launches all parties
concurrently:

```powershell
.\run.ps1
```

The default experiment runs five repetitions at 10,000, 25,000, and 50,000
combined node-plus-edge tuples, with a 20% node share and a maximum outdegree
cap of 32. To choose a smaller or different setup:

```powershell
.\run.ps1 -Sizes @(10000, 25000) -Repetitions 2 -MaxDegree 32
```

Each party process loads only its own two share arrays. The local experiment
controller generates the graph, distributes separately stored replicated
shares, and retains a plaintext reference outside the party input directories
for post-run validation. The parties never call reconstruction code.

## Protocol and measurements

The Section 5.1 implementation applies the same pairwise-seed `Shuffle-pair`
transformation three times in the order `(1,2,3)`, `(2,3,1)`, `(3,1,2)`. Each
call sends one masked table in each direction between the first two parties;
the third party derives its two output masks from its pairwise seeds.

The Section 5.2 implementation follows Figure 5: pairwise seeds derive
`pi12`, `pi31`, `pi23`, masks `Z12`, `Z31`, `Z23`, and output shares `Atilde`
and `Btilde`. Round 1 sends `X2` from Party 1 to Party 2 and `Y1` from Party 2
to Party 3. Round 2 exchanges the masked intermediate shares between Parties
2 and 3. Parties retain only their two local replicated shares.

Reported protocol rounds are logical MPC rounds. Individual TCP send and
receive operations are separately counted in the raw reports. TCP byte counts
are bytes passed through the socket API, including the 8-byte framing header
and small synchronization messages; IP and link-layer headers are not counted.
Pairwise-seed setup communication is reported separately in
`preprocessing.csv`. It is seed setup for this experiment, not a claim that the
paper's graph initialization phase is offline preprocessing.

The row encoding is three `uint32` fields `(src,dst,value)` (12 bytes). The
input generator creates directed graphs with no parallel edges or self-loops,
20% node tuples and 80% edge tuples. Input table shares use OS cryptographic
randomness. Pairwise PRFs use domain-separated HMAC-SHA256 streams; permutations
use Fisher-Yates with rejection sampling.

## Output files

Every run is written to a timestamped subdirectory of `results/`:

- `shuffle_raw.csv`: per-party raw measurements for each protocol, size, and
  repetition.
- `shuffle_summary.csv`: mean and sample standard deviation by size/protocol.
- `party_summary.csv`: per-party communication and computation breakdown.
- `preprocessing.csv`: pairwise seed setup costs.
- `correctness.csv`: replicated-share and row-multiset checks.
- `benchmark_report.md`: machine metadata, tables, measurement definitions,
  and scope.
- `communication_scaling.png`, `computation_scaling.png`,
  `party_breakdown.png`.

Local results are measurements from this laptop, not a reproduction of the
authors' server hardware. Generated inputs, shares, and party JSON reports are
also retained under `results/` for audit; they are excluded from Git by
`.gitignore`.

## Security assumptions and limitations

The shuffle code follows the semi-honest protocol flow and assumes parties
follow the protocol. It does not implement malicious-security checks. The
processes run under one local OS account on loopback TCP, so this is a protocol
simulation and benchmark harness, not a hardened multi-host deployment.


## Reference

Araki, Furukawa, Ohara, Pinkas, Rosemarin, and Tsuchida, “Secure Graph
Analysis at Scale,” CCS 2021. <https://doi.org/10.1145/3460120.3484560>
