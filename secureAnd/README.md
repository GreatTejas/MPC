# Two-party GMW AND Gate

This demonstrates Boolean additive sharing, local XOR gates, an OT-based GMW AND gate, and the
circuit `f(a,b,c) = (a AND b) XOR c`. Parties run as separate Python processes
and exchange framed JSON messages over loopback TCP.

## Setup and run

From the repository root (PowerShell):

```powershell
cd secureAnd
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python run_demo.py --a 1 --b 1 --c 0
```

The default inputs are `a=b=c=1`; select any input bits with `--a`, `--b`, and
`--c`. The demo starts Party 0 and Party 1 as distinct processes. Party 0
listens on `127.0.0.1:39431` and Party 1 connects. Choose another port using
`--port` if needed. For a manually chosen case, the final output should equal
the plaintext check printed by the controller.

## Sharing and gates

Each bit `x` is represented as shares `(x0,x1)` with `x=x0 XOR x1`. Party 0
owns input `a`: it samples random `a0`, keeps it, and sends `a1=a XOR a0` to
Party 1 over TCP. Party 1 owns inputs `b,c`: it samples and keeps random
`b1,c1`, then sends `b0=b XOR b1`, `c0=c XOR c1` to Party 0 over TCP. Each
party keeps only its own share of each input. This exchange completes before
GMW evaluation. XOR gates are local: each party XORs its corresponding wire
shares.

For an AND input `a=a0 XOR a1`, `b=b0 XOR b1`, expand:

```text
a AND b = (a0 AND b0) XOR (a0 AND b1) XOR (a1 AND b0) XOR (a1 AND b1)
```

The diagonal terms are local. Party 0 sends `(r1, r1 XOR a0)` in OT with
Party 1's `b1` as the choice, producing the shared cross term `a0 AND b1`.
Then Party 1 sends `(r2, r2 XOR a1)` in a second OT with Party 0's `b0` as
the choice, producing `a1 AND b0`. The sender keeps its random mask and the
receiver keeps the selected masked bit. Each party XORs its local diagonal
term with its two cross-term shares. The party output shares XOR to `a AND b`;
the gate is not reconstructed during evaluation. The final circuit wire alone
is reconstructed by the demo controller for verification.

## RSA 1-out-of-2 OT

The implementation uses the RSA blinding 1-out-of-2 OT construction presented
in [Yale CPSC 467 Lecture 23](https://zoo.cs.yale.edu/classes/cs467/2020f/lectures/ln23.pdf#page=19),
adapted from David Wagner's Berkeley CS276 lecture notes. The sender generates
a fresh RSA key `(N,e,d)`, random RSA-domain keys `k0,k1`, and sends the public
key, `y0=k0^e mod N`, `y1=k1^e mod N`, plus the two bits masked with
SHA-256-derived pads from `k0` and `k1`. The receiver chooses bit `b` and a
random invertible `r`, then sends `y_b * r^e mod N`. The sender RSA-decrypts
that blinded value and returns the result. The receiver multiplies by `r^-1`
to recover only `k_b`, then unmasks bit `b`.

The sender cannot identify the chosen branch from the blinded RSA request,
while the receiver needs to invert RSA to recover the unchosen key. This
educational protocol relies on RSA's one-wayness and its semi-honest execution
assumption; the cited lecture notes explicitly frame the simple blinding
construction for semi-honest parties. RSA key generation and raw RSA
operations use PyCryptodome. OAEP is not interchangeable because this
construction relies on RSA's multiplicative property; the adapter calls
PyCryptodome's low-level raw RSA operations for that reason. Do not use it for real
secrets: it omits malicious-party protections, authentication, robust handling
of adversarial malformed inputs, and production-grade composition. The
SHA-256 key-to-bit mapping is a compact educational KDF, not a full OT
security proof.

This is a complete OT construction, not ordinary public-key encryption alone:
the receiver's random RSA blinding hides which of the two encrypted random
keys it selected, and it can unblind only the sender's one RSA response.

## What this prototype does not claim

- Parties run locally under one OS account. Process inspection is not a secure
  deployment boundary.
- There is no malicious security, fairness, authentication, OT extension.