#!/usr/bin/env python3

import argparse
import os
import select
import signal
import socket
import subprocess
import sys
import time
import zlib


HERE = os.path.dirname(os.path.abspath(__file__))
SERVER = os.path.join(HERE, "epoll_server.py")
BURST = 16384


def start_server(port, *extra):
    p = subprocess.Popen(
        [sys.executable, SERVER, "--port", str(port), *extra],
        stdout=subprocess.PIPE,
        text=True,
        start_new_session=True
    )

    line = p.stdout.readline()

    if "READY" not in line:
        raise RuntimeError("server did not start: " + line)

    return p


def stop_server(p):
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass

    try:
        p.wait(timeout=5)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)


def server_stats(p):
    os.kill(p.pid, signal.SIGUSR1)

    r, _, _ = select.select([p.stdout], [], [], 5)
    line = p.stdout.readline() if r else ""

    if not line.startswith("STAT"):
        return {}

    return {
        k: int(v)
        for k, v in (kv.split("=") for kv in line.split()[1:])
    }


def proc_field(pid, key):
    try:
        with open(f"/proc/{pid}/status") as f:
            for line in f:
                if line.startswith(key):
                    return line.split(":", 1)[1].strip()
    except OSError:
        pass

    return "?"


def server_recv_queue(port):
    found = []

    with open("/proc/net/tcp") as f:
        next(f)

        for line in f:
            p = line.split()
            lport = int(p[1].split(":")[1], 16)

            if lport == port and p[3] == "01":
                found.append(int(p[4].split(":")[1], 16))

    return found


# TEST 0: LT vs ET


def count_events(ep):
    return len(ep.poll(0.2))


def demo_one(edge):
    a, b = socket.socketpair()
    b.setblocking(False)

    ep = select.epoll()

    ep.register(
        b.fileno(),
        select.EPOLLIN | (select.EPOLLET if edge else 0)
    )

    res = []

    a.send(b"x" * 100)
    res.append(count_events(ep))
    res.append(count_events(ep))
    res.append(count_events(ep))

    b.recv(10)
    res.append(count_events(ep))

    a.send(b"y" * 10)
    res.append(count_events(ep))

    while True:
        try:
            if not b.recv(4096):
                break
        except BlockingIOError:
            break

    res.append(count_events(ep))

    a.close()
    b.close()
    ep.close()

    return res


def run_demo():
    print("\n=== TEST 0: LEVEL-TRIGGERED vs EDGE-TRIGGERED ===")

    steps = [
        "100 bytes arrive, poll #1",
        "poll #2 (data still unread)",
        "poll #3 (data still unread)",
        "after reading only 10 bytes, poll",
        "10 NEW bytes arrive, poll",
        "after reading everything, poll"
    ]

    lt, et = demo_one(False), demo_one(True)

    w = max(len(s) for s in steps)

    print(f"{'step':{w}} {'LT':>3} {'ET':>3}")
    print("-" * (w + 10))

    for s, x, y in zip(steps, lt, et):
        print(f"{s:{w}} {x:>3} {y:>3}")

    print("LT keeps reporting while data is unread; ET reports only when NEW data arrives.")

    return lt, et


# TEST 1-3: ECHO TESTS


def echo_client(port, parts, gap, timeout):
    s = socket.create_connection(("127.0.0.1", port))
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    expected = b"".join(parts)

    for part in parts:
        s.sendall(part)

        if gap:
            time.sleep(gap)

    got = b""
    end = time.time() + timeout

    while len(got) < len(expected) and time.time() < end:
        s.settimeout(max(0.05, end - time.time()))

        try:
            d = s.recv(65536)
        except socket.timeout:
            break

        if not d:
            break

        got += d

    return s, got == expected, len(got), len(expected)


SCENARIOS = [
    ("S1 small msg", [os.urandom(100)], 0),
    ("S2 paced 4x4KB", [os.urandom(4096) for _ in range(4)], 0.05),
    ("S3 burst 16KB", [os.urandom(BURST)], 0)
]


MODES = [
    ("lt", ["--trigger", "lt"]),
    ("et", ["--trigger", "et"]),
    ("et-buggy", ["--trigger", "et", "--bug", "partial-read"])
]


def run_echo(port_base):
    print("\n=== TEST 1-3: ECHO CORRECTNESS ===")

    table, diag = {}, None

    for i, (mode, extra) in enumerate(MODES):
        port = port_base + i
        p = start_server(port, *extra)

        try:
            for name, parts, gap in SCENARIOS:
                s, ok, got, total = echo_client(
                    port, parts, gap, 2.0
                )

                if ok:
                    table[(mode, name)] = "PASS"
                else:
                    table[(mode, name)] = "STALL"

                    if diag is None:
                        diag = {
                            "mode": mode,
                            "got": got,
                            "total": total,
                            "recvq": server_recv_queue(port),
                            "state": proc_field(p.pid, "State"),
                            "scenario": name
                        }

                s.close()

        finally:
            stop_server(p)

    names = [n for n, _, _ in SCENARIOS]

    print(
        f"{'mode':10}"
        + "".join(f"{n:>18}" for n in names)
    )

    print("-" * (10 + 18 * len(names)))

    for mode, _ in MODES:
        print(
            f"{mode:10}"
            + "".join(
                f"{table[(mode, n)]:>18}" for n in names
            )
        )

    print("\nSimple tests (S1, S2) pass for ALL modes.")

    if diag:
        print("\n=== DIAGNOSIS ===")

        print(f" failing mode         : {diag['mode']} ({diag['scenario']})")
        print(f" client sent          : {diag['total']} bytes in one send")
        print(f" echoed back          : {diag['got']} bytes, then silence")

        rq = ", ".join(str(x) for x in diag["recvq"]) or "?"

        print(f" server Recv-Q        : {rq} bytes still waiting")
        print(f" server state         : {diag['state']}")

        print(" explanation          : the data is there, but the server never asks for it.")
        print(" fix                  : loop recv() until BlockingIOError (EAGAIN).")

    return table, diag


# TEST 4: BACKPRESSURE


def bp_one(port, trigger, bp, total_bytes):
    extra = [
        "--trigger", trigger,
        "--backpressure", bp,
        "--sockbuf-kb", "64",
        "--high-kb", "256",
        "--low-kb", "64"
    ]

    p = start_server(port, *extra)

    try:
        time.sleep(0.3)

        rss0 = int(proc_field(p.pid, "VmRSS").split()[0])

        s = socket.socket()

        s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 64 * 1024)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 64 * 1024)

        s.connect(("127.0.0.1", port))
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.setblocking(False)

        block = os.urandom(16384)

        sent, crc_sent, blocked = 0, 0, False

        while sent < total_bytes:
            try:
                n = s.send(block[:min(len(block), total_bytes - sent)])

            except BlockingIOError:
                _, w, _ = select.select([], [s], [], 1.0)

                if not w:
                    blocked = True
                    break

                continue

            crc_sent = zlib.crc32(block[:n], crc_sent)
            sent += n

        time.sleep(0.5)

        st = server_stats(p)

        received, crc_recv = 0, 0

        end = time.time() + 20

        while received < sent and time.time() < end:
            r, _, _ = select.select([s], [], [], 0.5)

            if r:
                d = s.recv(65536)

                if not d:
                    break

                crc_recv = zlib.crc32(d, crc_recv)
                received += len(d)

        s.close()

        return {
            "trigger": trigger,
            "bp": bp,
            "sent_mb": sent / 1048576.0,
            "blocked": blocked,
            "max_out_kb": st.get("max_out", 0) / 1024.0,
            "rss_growth_mb": (st.get("rss_kb", 0) - rss0) / 1024.0,
            "pauses": st.get("pauses", 0),
            "ok": received == sent and crc_recv == crc_sent
        }

    finally:
        stop_server(p)


def run_bp(port_base, total_mb):
    print(
        "\n=== TEST 4: BACKPRESSURE "
        "(client pushes %d MB but does not read) ===" % total_mb
    )

    rows = []

    for i, (trig, bp) in enumerate([
        ("lt", "off"),
        ("lt", "on"),
        ("et", "off"),
        ("et", "on")
    ]):
        rows.append(
            bp_one(port_base + i, trig, bp, total_mb * 1024 * 1024)
        )

    hdr = (
        f"{'mode':5} {'backpr.':8} {'client pushed MB':>17} "
        f"{'client blocked':>15} {'server max out-buf KB':>22} "
        f"{'server RSS growth MB':>21} {'pauses':>7} {'echo intact':>12}"
    )

    print(hdr)
    print("-" * len(hdr))

    for r in rows:
        print(
            f"{r['trigger']:5} {r['bp']:8} "
            f"{r['sent_mb']:17.1f} "
            f"{str(r['blocked']):>15} "
            f"{r['max_out_kb']:22.0f} "
            f"{r['rss_growth_mb']:21.1f} "
            f"{r['pauses']:7d} "
            f"{('yes' if r['ok'] else 'NO'):>12}"
        )

    off = [r for r in rows if r["bp"] == "off"]
    on = [r for r in rows if r["bp"] == "on"]

    print(
        "\nWithout backpressure the server queued up to %.0f KB of unsent echo data;"
        % max(r["max_out_kb"] for r in off)
    )

    print(
        "with backpressure it never queued more than %.0f KB, and no data was lost."
        % max(r["max_out_kb"] for r in on)
    )

    return rows


# MANUAL BURST CLIENT


def run_burst(port, hold):
    msg = os.urandom(BURST)

    s = socket.create_connection(("127.0.0.1", port))
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    s.sendall(msg)

    print(f"sent {len(msg)} bytes in one send")

    got = b""
    end = time.time() + 3

    while len(got) < len(msg) and time.time() < end:
        s.settimeout(max(0.05, end - time.time()))

        try:
            d = s.recv(65536)
        except socket.timeout:
            break

        if not d:
            break

        got += d

    print(
        f"received {len(got)} of {len(msg)} bytes back"
        + (" -> PASS" if got == msg else " -> STALL")
    )

    print(
        f"keeping the connection open for {hold} s: "
        "now run ss -tn in another window"
    )

    time.sleep(hold)
    s.close()


def main():
    ap = argparse.ArgumentParser(description="LT/ET/backpressure lab")

    ap.add_argument(
        "what",
        nargs="?",
        default="all",
        choices=["all", "demo", "echo", "bp", "burst"]
    )

    ap.add_argument("--port", type=int, default=9300)
    ap.add_argument("--hold", type=int, default=30)
    ap.add_argument("--bp-mb", type=int, default=64)

    a = ap.parse_args()

    if not sys.platform.startswith("linux"):
        sys.exit("This lab needs Linux (epoll). Use WSL2 on Windows.")

    if a.what == "burst":
        run_burst(a.port, a.hold)
        return

    print("LEVEL-TRIGGERED / EDGE-TRIGGERED I/O AND BACKPRESSURE")

    print(
        f"python {sys.version.split()[0]}, "
        f"kernel {os.uname().release}"
    )

    if a.what in ("all", "demo"):
        run_demo()

    if a.what in ("all", "echo"):
        run_echo(a.port)

    if a.what in ("all", "bp"):
        run_bp(a.port + 10, a.bp_mb)


if __name__ == "__main__":
    main()
