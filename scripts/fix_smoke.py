#!/usr/bin/env python3
"""Smoke test for the FIX simulator: Logon, one limit order, Logout.

Usage: python3 scripts/fix_smoke.py [--host 127.0.0.1] [--port 9876] [--wait 60]
Exit code 0 means the simulator answered the Logon and sent an ExecutionReport.
"""
from __future__ import annotations

import argparse
import socket
import sys
import time
from datetime import datetime, timezone

SOH = "\x01"


def ts() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H:%M:%S.%f")[:-3]


def encode(msg_type: str, seq: int, fields: list[tuple[int, str]]) -> bytes:
    head = [(35, msg_type), (49, "CLIENT"), (56, "SIMULATOR"), (34, str(seq)), (52, ts())]
    body = "".join(f"{tag}={val}{SOH}" for tag, val in head + fields)
    msg = f"8=FIX.4.4{SOH}9={len(body)}{SOH}{body}"
    checksum = sum(msg.encode()) % 256
    return f"{msg}10={checksum:03d}{SOH}".encode()


def split_messages(buf: bytes) -> tuple[list[dict[str, str]], bytes]:
    """Cut complete messages (ending with the 10=NNN checksum field) off the buffer."""
    messages = []
    while True:
        i = buf.find(b"\x0110=")
        end = buf.find(b"\x01", i + 4) if i >= 0 else -1
        if end < 0:
            return messages, buf
        raw, buf = buf[: end + 1], buf[end + 1:]
        text = raw.decode(errors="replace").strip(SOH)
        messages.append(dict(f.split("=", 1) for f in text.split(SOH) if "=" in f))


def read_until(sock: socket.socket, want: str, timeout: float, status: str | None = None) -> list[dict[str, str]]:
    """Read messages until one of type `want` (and OrdStatus `status`, if given) arrives or the timeout passes."""
    sock.settimeout(0.5)
    buf, seen = b"", []
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            chunk = sock.recv(4096)
        except socket.timeout:
            continue
        if not chunk:
            break
        messages, buf = split_messages(buf + chunk)
        for m in messages:
            seen.append(m)
            if m.get("58"):
                print(f"  {m.get('35')}: {m['58']}")
            if m.get("35") == want and (status is None or m.get("39") == status):
                return seen
    return seen


def logon(host: str, port: int, wait: float) -> socket.socket | None:
    """Connect and log on, retrying until `wait` seconds pass.

    Docker accepts connections on the mapped port before the JVM inside listens,
    so early attempts may be reset; those are retried.
    """
    deadline = time.time() + wait
    while True:
        try:
            sock = socket.create_connection((host, port), timeout=5)
            sock.sendall(encode("A", 1, [(98, "0"), (108, "30"), (141, "Y")]))
            if any(m.get("35") == "A" for m in read_until(sock, "A", 10)):
                return sock
            sock.close()
        except OSError:
            pass
        if time.time() > deadline:
            return None
        time.sleep(2)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=9876)
    ap.add_argument("--wait", type=float, default=0, help="seconds to wait for the port")
    args = ap.parse_args()

    sock = logon(args.host, args.port, args.wait)
    if sock is None:
        print("FAIL: no Logon reply")
        return 1
    print("Logon accepted")

    order = [(11, f"smoke-{int(time.time())}"), (21, "1"), (55, "BTCUSDT"), (54, "1"),
             (60, ts()), (38, "1"), (40, "2"), (44, "100")]
    sock.sendall(encode("D", 2, order))
    # The simulator answers with ExecutionReports: OrdStatus 0 (New), then 2 (Filled).
    reports = [m for m in read_until(sock, "8", 10, status="2") if m.get("35") == "8"]
    statuses = [m.get("39") for m in reports]
    print("ExecutionReports, OrdStatus:", ", ".join(s or "?" for s in statuses) or "none")
    if "2" not in statuses:
        print("FAIL: the order was not filled")
        return 1

    sock.sendall(encode("5", 3, []))
    sock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
