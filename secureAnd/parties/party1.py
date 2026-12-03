"""Party 1: GMW circuit participant and TCP client."""
from __future__ import annotations

import argparse
import socket
import time

from .common import SocketChannel
from ..protocols.gmw import gmw_and, local_xor
from ..sharing.input_protocol import share_owned_inputs_party1


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=39431)
    parser.add_argument("--b", type=int, choices=(0, 1), required=True)
    parser.add_argument("--c", type=int, choices=(0, 1), required=True)
    args = parser.parse_args()
    sock = socket.socket()
    for attempt in range(100):
        try:
            sock.connect(("127.0.0.1", args.port))
            break
        except ConnectionRefusedError:
            if attempt == 99:
                raise
            time.sleep(0.1)
    with sock:
        ch = SocketChannel(sock, 1)
        shares = share_owned_inputs_party1(ch, args.b, args.c)
        print(f"PARTY 1: input shares a1,b1,c1={tuple(shares)}", flush=True)
        print("PARTY 1: input sharing completed over TCP; evaluating AND with OT", flush=True)
        start = time.perf_counter()
        d1 = gmw_and(ch, shares[0], shares[1])
        z1 = local_xor(d1, shares[2])
        elapsed = time.perf_counter() - start
        ch.recv()
        print(f"PARTY 1: output share z1={z1}; elapsed={elapsed:.3f}s", flush=True)
        print(f"RESULT z1={z1}", flush=True)


if __name__ == "__main__":
    main()
