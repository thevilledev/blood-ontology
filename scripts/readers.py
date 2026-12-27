"""Check committed HTTP snapshots under eight readers and one durable writer."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile
import threading
import time

from smoke import request, server


def generation(port):
    query = "SELECT ?a ?b WHERE { <urn:s> <urn:left> ?a ; <urn:right> ?b }"
    status, data = request(port, "POST", "/sparql", query, Accept="text/csv")
    assert status == 200, (status, data)
    header, row = data.splitlines()
    assert header == b"a,b", header
    left, right = row.split(b",")
    assert left == right, row
    return int(left)


def exercise(binary, seconds):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        source = root / "pair.nt"
        source.write_text('<urn:s> <urn:left> "0" .\n<urn:s> <urn:right> "0" .\n')
        store = root / "store"
        subprocess.run([binary, "load", "--store", store, source], check=True)
        command = [binary, "serve", "--store", store]
        log = root / "events"
        with server([*command, "--workers", "9", "--allow-update"], log) as (process, port):
            assert generation(port) == 0
            start = threading.Barrier(9, timeout=10)
            stop = threading.Event()

            def reader():
                previous = 0
                count = 0
                start.wait()
                while not stop.is_set():
                    current = generation(port)
                    assert current >= previous, (previous, current)
                    previous = current
                    count += 1
                    stop.wait(0.01)
                return count

            with ThreadPoolExecutor(max_workers=8) as pool:
                readers = [pool.submit(reader) for _ in range(8)]
                start.wait()
                end = time.monotonic() + seconds
                writes = 0
                try:
                    while time.monotonic() < end:
                        writes += 1
                        update = ('CLEAR DEFAULT; INSERT DATA { <urn:s> '
                                  f'<urn:left> "{writes}" ; <urn:right> "{writes}" }}')
                        status, data = request(port, "POST", "/update", update, "application/sparql-update")
                        assert status == 204, (status, data)
                        assert generation(port) == writes
                        for future in readers:
                            if future.done():
                                future.result()
                        time.sleep(0.05)
                finally:
                    stop.set()
                counts = [future.result() for future in readers]
                assert min(counts) > 0 and writes > 0
            for line in Path(f"/proc/{process.pid}/status").read_text().splitlines():
                if line.startswith("VmHWM:"):
                    print(line)
        with server(command, log) as (_, port):
            assert generation(port) == writes
        print(f"{sum(counts)} reads, {writes} writes, restart verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--bonto", type=Path, default=Path("./bonto"))
    args = parser.parse_args()
    exercise(args.bonto.resolve(), args.seconds)
