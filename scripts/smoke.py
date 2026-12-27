"""Exercise a built bonto over loopback HTTP and MCP stdio."""

import argparse
from contextlib import contextmanager
import http.client
import json
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time


def request(port, method, path, body="", kind="application/sparql-query", **headers):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        connection.request(method, path, body, {"Content-Type": kind, **headers})
        response = connection.getresponse()
        return response.status, response.read()
    finally:
        connection.close()


def ready(process, port):
    until = time.monotonic() + 30
    while time.monotonic() < until:
        if process.poll() is not None:
            raise RuntimeError(f"server exited with {process.returncode}")
        try:
            if request(port, "GET", "/")[0] == 200:
                return
        except (ConnectionError, http.client.RemoteDisconnected):
            pass
        time.sleep(0.03)
    raise TimeoutError("server did not become ready")


@contextmanager
def server(command, log):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    with log.open("ab") as errors:
        with subprocess.Popen([*command, "--port", str(port)], stderr=errors) as process:
            try:
                ready(process, port)
                yield process, port
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    raise


def check_http(binary, store, log, supervisor):
    command = [binary, "serve", "--store", store]
    update = "application/sparql-update"
    insert = "INSERT DATA { <urn:new> <urn:p> 42 }"
    ask = "ASK { <urn:new> <urn:p> 42 }"
    with server([*command, "--max-body", "128", "--max-work", "20"], log) as (_, port):
        assert request(port, "POST", "/update", insert, update)[0] == 403
        for method in ("POST", "PUT", "DELETE"):
            assert request(port, method, "/data?default", "", "text/turtle")[0] == 403
        assert request(port, "POST", "/sparql", "ASK {")[0] == 400
        assert request(port, "POST", "/sparql", " " * 129)[0] == 413
        assert request(port, "POST", "/sparql", "ASK { ?x ?p ?x }")[0] == 500
        assert request(port, "POST", "/sparql", ask, Accept="text/csv") == (200, b"false\n")
    with server([*command, "--allow-update"], log) as (_, port):
        for header in ({"Origin": "https://example.org"}, {"Host": "example.org"}):
            assert request(port, "POST", "/update", insert, update, **header)[0] == 403
        assert request(port, "POST", "/update", insert, update)[0] == 204
    with server(command, log) as (_, port):
        assert request(port, "POST", "/sparql", ask, Accept="text/csv") == (200, b"true\n")
    # The path query can exhaust its logical work budget in 97 ms on CI.
    # Give the watchdog a clear margin to interrupt it first.
    guarded = [sys.executable, supervisor, "--bonto", binary, "--store", store, "--seconds", "0.02"]
    for workers in ("1", "2"):
        previous = log.read_bytes().count(b"bonto.watchdog outcome=timeout")
        with server([*guarded, "--workers", workers], log) as (process, port):
            try:
                request(port, "POST", "/sparql", "ASK { ?s <urn:p>+ ?o }")
            except (ConnectionResetError, http.client.RemoteDisconnected):
                pass
            else:
                raise AssertionError("slow query completed before watchdog interruption")
            ready(process, port)
            assert request(port, "POST", "/sparql", ask, Accept="text/csv") == (200, b"true\n")
        assert log.read_bytes().count(b"bonto.watchdog outcome=timeout") == previous + 1
    events = log.read_text()
    for outcome in ("saved", "limit", "timeout"):
        assert f"outcome={outcome}" in events, outcome
    assert "urn:new" not in events


def check_mcp(binary, store):
    messages = [
        {"id": 1, "method": "initialize", "params": {"protocolVersion": "2025-11-25",
         "capabilities": {}, "clientInfo": {"name": "smoke", "version": "1"}}},
        {"method": "notifications/initialized"},
        {"id": 2, "method": "tools/call", "params": {"name": "sparql_query",
         "arguments": {"query": "ASK { <urn:new> <urn:p> 42 }"}}},
    ]
    payload = "".join(json.dumps({"jsonrpc": "2.0", **m}) + "\n" for m in messages)
    output = subprocess.check_output([binary, "mcp", "--store", store],
                                     input=payload, text=True, timeout=30)
    replies = [json.loads(line) for line in output.splitlines()]
    assert [reply["id"] for reply in replies] == [1, 2]
    assert replies[1]["result"]["content"][0]["text"].strip() == "true"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bonto", type=Path, default=Path("./bonto"))
    parser.add_argument("--supervisor", type=Path, default=Path(__file__).with_name("serve_readonly.py"))
    args = parser.parse_args()
    binary = args.bonto.resolve()
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        source = root / "chain.nt"
        source.write_text("".join(f"<urn:{i}> <urn:p> <urn:{i+1}> .\n" for i in range(4000)))
        store = root / "store"
        subprocess.run([binary, "load", "--store", store, source], check=True, timeout=60)
        bulk = root / "bulk"
        subprocess.run([binary, "bulk", "--store", bulk, source], check=True, timeout=60)
        result = subprocess.check_output([binary, "lookup", "--store", bulk, "--subject", "urn:3999"],
                                         timeout=10)
        assert result.strip() == b"<urn:3999> <urn:p> <urn:4000> .", result
        log = root / "events"
        try:
            check_http(binary, store, log, args.supervisor)
            check_mcp(binary, store)
        except Exception:
            print(log.read_text()[-2000:], file=sys.stderr)
            raise
    print("HTTP, restart, watchdog and MCP checks passed")


if __name__ == "__main__":
    main()
