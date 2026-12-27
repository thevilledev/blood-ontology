"""Linux capacity probe. Run on an idle host with the candidate binary."""

import argparse
import json
import math
from pathlib import Path
import platform
import shutil
import statistics
import subprocess
import tempfile
import time

from smoke import request, server


def millis(start):
    return round(1000 * (time.monotonic() - start), 2)


def timings(values):
    return {"median_ms": round(statistics.median(values), 2),
            "p95_ms": sorted(values)[math.ceil(len(values) * 0.95) - 1]}


def size(folder):
    return sum(path.stat().st_size for path in folder.rglob("*") if path.is_file())


def dataset(path, count):
    with path.open("w") as out:
        for i in range(count):
            if i % 1000 == 0:
                print(f'<urn:s{i}> <urn:text> "{"x" * 2048}" <urn:notes> .', file=out)
            else:
                print(f"<urn:s{i}> <urn:group> <urn:g{i % 100}> <urn:data> .", file=out)


def measure(binary, folder, count, runs):
    source = folder / "data.nq"
    store = folder / "store"
    dataset(source, count)
    rss = folder / "load.rss"
    start = time.monotonic()
    subprocess.run(["/usr/bin/time", "-f", "%M", "-o", rss, binary, "load",
                    "--store", store, source], check=True)
    result = {"quads": count, "load_ms": millis(start), "load_peak_kib": int(rss.read_text()),
              "initial_bytes": size(store)}
    start = time.monotonic()
    with server([binary, "serve", "--allow-update", "--store", store], folder / "log") as (proc, port):
        result["startup_ms"] = millis(start)
        queries, updates = [], []
        for i in range(runs):
            start = time.monotonic()
            status, body = request(port, "POST", "/sparql",
                                   "SELECT (COUNT(*) AS ?n) WHERE { ?s <urn:group> <urn:g1> . "
                                   "?s <urn:group> ?g }", Accept="text/csv")
            assert status == 200 and int(body.splitlines()[1]) == count // 100
            queries.append(millis(start))
            for action in ("INSERT", "DELETE"):
                start = time.monotonic()
                status, _ = request(port, "POST", "/update",
                                    f"{action} DATA {{ <urn:new{i}> <urn:flag> 1 }}",
                                    "application/sparql-update")
                assert status == 204, status
                updates.append(millis(start))
        result["query"] = timings(queries)
        result["update"] = timings(updates)
        status = Path(f"/proc/{proc.pid}/status").read_text()
        result["server_peak_kib"] = int(status.split("VmHWM:")[1].split()[0])
    saves = [dict(field.split("=") for field in line.split()[1:])
             for line in (folder / "log").read_text().splitlines() if line.startswith("bonto.save ")]
    assert len(saves) == 2 * runs
    for field in ("staged_quads", "sorted_quads", "inspected_quads"):
        result[field] = max(int(save[field]) for save in saves)
        assert result[field] == (1 if field == "staged_quads" else count + 1), (field, result)
    result["save"] = timings([int(save["save_ms"]) for save in saves])
    result["final_bytes"] = size(store)
    restored = folder / "restored"
    start = time.monotonic()
    shutil.copytree(store, restored)
    answer = subprocess.check_output([binary, "query", "--store", restored, "-e",
                                      "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"])
    assert int(answer.splitlines()[1]) == count
    result["restore_verify_ms"] = millis(start)
    return result


def expansion(binary, folder):
    source = folder / "hierarchy.ttl"
    with source.open("w") as out:
        print("@prefix : <http://example.org/> .", file=out)
        print("@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .", file=out)
        for i in range(10):
            print(f":c{i} rdfs:subClassOf :c{i+1} .", file=out)
        for i in range(1000):
            print(f":s{i} a :c0 .", file=out)
    store = folder / "rules"
    start = time.monotonic()
    subprocess.run([binary, "load", "--reason", "--store", store, source], check=True)
    result = {"reason_load_ms": millis(start)}
    with server([binary, "serve", "--store", store, "--allow-update"], folder / "log") as (_, port):
        start = time.monotonic()
        status, body = request(port, "POST", "/sparql",
                               "SELECT (COUNT(*) AS ?n) WHERE { ?x a <http://example.org/c10> . "
                               "?y a <http://example.org/c10> }", Accept="text/csv")
        assert status == 500 and b"limit" in body, (status, body)
        result["dense_join_refusal_ms"] = millis(start)
        start = time.monotonic()
        status, _ = request(port, "POST", "/update",
                            "DELETE DATA { <http://example.org/s0> a <http://example.org/c0> }",
                            "application/sparql-update")
        assert status == 204
        result["recompute_ms"] = millis(start)
        status, body = request(port, "POST", "/sparql",
                               "SELECT (COUNT(*) AS ?n) WHERE { ?x a <http://example.org/c10> }",
                               Accept="text/csv")
        assert status == 200 and int(body.splitlines()[1]) == 999
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bonto", type=Path, default=Path("./bonto"))
    parser.add_argument("--runs", type=int, default=20)
    parser.add_argument("sizes", type=int, nargs="+")
    args = parser.parse_args()
    if args.runs < 1 or any(n < 100 or n % 100 for n in args.sizes):
        parser.error("use positive runs and positive multiples of 100 quads")
    print(json.dumps({"platform": platform.platform(), "runs": args.runs}), flush=True)
    with tempfile.TemporaryDirectory() as directory:
        print(json.dumps(expansion(args.bonto.resolve(), Path(directory))), flush=True)
    for n in args.sizes:
        with tempfile.TemporaryDirectory() as directory:
            print(json.dumps(measure(args.bonto.resolve(), Path(directory), n, args.runs)), flush=True)
