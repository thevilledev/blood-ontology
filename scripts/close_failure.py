"""Simulate a lost close acknowledgement in a disposable build only."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from smoke import request, server


def build_faulty(root):
    for directory in ("apps", "pkg"):
        shutil.copytree(directory, root / directory)
    for name in ("workspace.blood", "package.lock"):
        shutil.copy(name, root)

    source = root / "pkg/persist/persist.blood"
    code = source.read_text()
    close = "let closed = try db.close()"
    if code.count(close) != 1:
        raise RuntimeError("expected one save close site")
    # Run the real close, then return an I/O error through the normal error path.
    code = code.replace(close, "let closed = try lost_ack(move db)")
    source.write_text(code + """
priv fn lost_ack(move db: kv.KvDb) needs { std.sys.Fs } fails { kv.Error } {
    db.close()?
    fail kv.Error.Io
}
""")
    binary = root / "faulty"
    subprocess.run(["blood", "pkg", "fetch"], cwd=root, check=True)
    subprocess.run(["blood", "build", "bonto.main", "-o", binary], cwd=root, check=True)
    return binary


def check(root, faulty, workers, method, path, body, kind):
    binary = Path("bonto").resolve()
    store = root / f"{method}-{workers}"
    log = root / f"{method}-{workers}.log"
    seed = root / "seed.nt"
    seed.write_text('<urn:a> <urn:p> "old" .\n')
    subprocess.run([binary, "load", "--store", store, seed], check=True)
    args = ["serve", "--store", store, "--allow-update", "--workers", str(workers)]
    query = "SELECT ?v WHERE { <urn:a> <urn:p> ?v } ORDER BY ?v"
    with server([faulty, *args], log) as (_, port):
        status, message = request(port, method, path, body, kind)
        assert status == 503 and b"cannot close the store" in message, (status, message)
        assert request(port, "POST", "/sparql", query)[0] == 503
        assert request(port, "DELETE", "/data?default")[0] == 503

    with server([binary, *args], log) as (_, port):
        answer = request(port, "POST", "/sparql", query, Accept="text/csv")
        assert answer == (200, b"v\r\na\r\nb\r\n"), answer
        assert request(port, "DELETE", "/data?default")[0] == 204
    with server([binary, *args], log) as (_, port):
        assert request(port, "POST", "/sparql", query, Accept="text/csv") == (200, b"v\r\n")


    events = log.read_text()
    generations = [int(value) for value in re.findall(r"generation=(\d+)", events)]
    assert sorted(set(generations)) == [1, 2, 3], events


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        faulty = build_faulty(root)
        triples = '<urn:a> <urn:p> "a", "b" .'
        for workers in (1, 2):
            check(root, faulty, workers, "PUT", "/data?default", triples, "text/turtle")
            check(root, faulty, workers, "POST", "/update", "CLEAR DEFAULT ; INSERT DATA { " + triples + " }",
                  "application/sparql-update")
    print("Post-commit close failure recovery passed for both write routes")
