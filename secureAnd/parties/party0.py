"""Party 0: GMW circuit participant and initial TCP listener."""
from __future__ import annotations

import argparse
import socket
import time

from .common import SocketChannel
from ..protocols.gmw import gmw_and, local_xor
from ..sharing.input_protocol import share_owned_inputs_party0


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=39431)
    parser.add_argument("--a", type=int, choices=(0, 1), required=True)
    args = parser.parse_args()
    with socket.socket() as listener:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", args.port))
        listener.listen(1)
        print("PARTY 0: waiting for Party 1", flush=True)
        conn, _ = listener.accept()
        with conn:
            ch = SocketChannel(conn, 0)
            shares = share_owned_inputs_party0(ch, args.a)
            print(f"PARTY 0: input shares a0,b0,c0={tuple(shares)}", flush=True)
            print("PARTY 0: input sharing completed over TCP; evaluating AND with OT", flush=True)
            start = time.perf_counter()
            d0 = gmw_and(ch, shares[0], shares[1])
            z0 = local_xor(d0, shares[2])
            elapsed = time.perf_counter() - start
            ch.send({"type": "done"})
            print(f"PARTY 0: output share z0={z0}; elapsed={elapsed:.3f}s", flush=True)
            print(f"RESULT z0={z0}", flush=True)


if __name__ == "__main__":
    main()
