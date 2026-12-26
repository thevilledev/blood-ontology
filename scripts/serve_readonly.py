"""Supervise one read-only bonto store on Linux. Requires the matching binary."""

import argparse
import math
import os
from pathlib import Path
import resource
import selectors
import signal
import subprocess
import sys
import time


def monitor(worker, seconds):
    """The endpoint emits one pair of markers inside its serializing lock."""
    deadline = None
    pending = b""
    with selectors.DefaultSelector() as events:
        events.register(worker.stderr, selectors.EVENT_READ)
        while True:
            wait = None if deadline is None else deadline - time.monotonic()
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
                if line == b"bonto.begin read":
                    deadline = time.monotonic() + seconds
                elif line.startswith(b"bonto.end "):
                    deadline = None
                sys.stderr.buffer.write(line + b"\n")
            sys.stderr.flush()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bonto", type=Path, default=Path("./bonto"))
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("--port", type=int, default=3030)
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument("--memory-mib", type=int, default=4096)
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0 or args.memory_mib <= 0:
        parser.error("limits must be finite and positive")

    def limit_memory():
        limit = args.memory_mib * 1024 * 1024
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

    def shutdown(signum, frame):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, shutdown)
    command = [args.bonto.resolve(), "serve", "--store", args.store.resolve(),
               "--port", str(args.port)]
    while True:
        with subprocess.Popen(command, stderr=subprocess.PIPE, preexec_fn=limit_memory) as worker:
            try:
                if not monitor(worker, args.seconds):
                    return worker.wait()
            finally:
                if worker.poll() is None:
                    worker.kill()
                    worker.wait()


if __name__ == "__main__":
    sys.exit(main())
