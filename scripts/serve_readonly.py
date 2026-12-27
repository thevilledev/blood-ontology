"""Supervise one read-only bonto store on Linux. Requires the matching binary."""

import argparse
import errno
import math
import os
from pathlib import Path
import resource
import selectors
import signal
import socket
import subprocess
import sys
import time


def monitor(worker, seconds):
    """Track overlapping reads by ID. Serial requests have no ID."""
    deadlines = {}
    pending = b""
    with selectors.DefaultSelector() as events:
        events.register(worker.stderr, selectors.EVENT_READ)
        while True:
            wait = min(deadlines.values()) - time.monotonic() if deadlines else None
            if (wait is not None and wait <= 0) or not events.select(wait):
                worker.kill()
                worker.wait()
                print("bonto.watchdog outcome=timeout", file=sys.stderr, flush=True)
                return True
            data = os.read(worker.stderr.fileno(), 8192)
            if not data:
                return False
            lines = (pending + data).split(b"\n")
            pending = lines.pop()
            for line in lines:
                if line.startswith((b"bonto.begin ", b"bonto.end ")):
                    fields = line.split()
                    request_id = next((field for field in fields if field.startswith(b"id=")), None)
                    if fields[0] == b"bonto.begin":
                        deadlines[request_id] = time.monotonic() + seconds
                    else:
                        deadlines.pop(request_id, None)
                sys.stderr.buffer.write(line + b"\n")
            sys.stderr.flush()


def wait_for_port_release(port):
    """Allow a killed worker's listener to close before the replacement binds."""
    deadline = time.monotonic() + 2
    while True:
        with socket.socket() as probe:
            # Match bonto's loopback listener, including TIME_WAIT handling.
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind(("127.0.0.1", port))
                return
            except OSError as error:
                if error.errno != errno.EADDRINUSE or time.monotonic() >= deadline:
                    raise
        time.sleep(0.05)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bonto", type=Path, default=Path("./bonto"))
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--port", type=int, default=3030)
    parser.add_argument("--workers", type=int, default=1, help="Concurrent HTTP workers in the supervised process")
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--memory-mib", type=int, default=4096)
    args = parser.parse_args()
    if not 1 <= args.workers <= 32:
        parser.error("expected 1 to 32 workers")
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.memory_mib <= 0:
        parser.error("limits must be finite and positive")

    def limit_memory():
        limit = args.memory_mib * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

    def shutdown(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, shutdown)
    command = [args.bonto.resolve(), "serve", "--store", args.store.resolve(),
               "--port", str(args.port), "--workers", str(args.workers)]
    while True:
        with subprocess.Popen(command, stderr=subprocess.PIPE, preexec_fn=limit_memory) as worker:
            try:
                if not monitor(worker, args.seconds):
                    return worker.wait()
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()
        wait_for_port_release(args.port)


if __name__ == "__main__":
    sys.exit(main())
