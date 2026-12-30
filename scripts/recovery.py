"""Offline store migration, compaction, restoration and rollback rehearsal."""

import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

DATA = """@prefix ex: <http://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
ex:Dog rdfs:subClassOf ex:Animal .
ex:rex a ex:Dog ; ex:owner _:shared .
ex:g { _:shared ex:name "Alex" . }
"""
PREFIX = "PREFIX ex: <http://example.org/> "
INFERRED = "GRAPH <urn:blood-ontology:inferred> { ex:rex a ex:Animal }"
OWNER = "ex:rex ex:owner ?x . GRAPH ex:g { ?x ex:name 'Alex' } FILTER(isBlank(?x))"


def run(binary, store, command, *args):
    return subprocess.check_output([binary, command, "--store", store, *args],
                                   timeout=30, text=True).strip()


def ask(binary, store, pattern):
    answer = run(binary, store, "query", "-e", PREFIX + "ASK { " + pattern + " }")
    assert answer in ("true", "false"), answer
    return answer == "true"


def verify(binary, store):
    assert ask(binary, store, OWNER)
    assert ask(binary, store, INFERRED)
    assert ask(binary, store, "ex:rex a ex:Dog")
    explanation = run(binary, store, "explain", "-t", "ex:rex a ex:Animal")
    assert "cax-sco" in explanation and "ex:rex" in explanation
    return explanation


def rehearse(root, previous, candidate):
    source = root / "data.trig"
    source.write_text(DATA)
    original = root / "original"
    rollback = root / "rollback"
    run(previous, original, "load", "--reason", source)
    expected = verify(previous, original)
    shutil.copytree(original, rollback)

    # Export with the matching reader before crossing kv table formats.
    live = root / "live"
    if previous != candidate:
        transfer = root / "transfer.trig"
        run(previous, original, "convert", "--to", "trig", "-o", transfer)
        run(candidate, live, "load", transfer)
        run(candidate, live, "index")
    else:
        shutil.copytree(original, live)
    assert verify(candidate, live) == expected
    backup = root / "backup"
    shutil.copytree(live, backup)
    upgraded = root / "upgraded"
    shutil.copytree(backup, upgraded)
    run(candidate, upgraded, "update", "-e", PREFIX + "CREATE GRAPH ex:empty")
    catalog_backup = root / "catalog-backup"
    shutil.copytree(upgraded, catalog_backup)
    assert ask(candidate, catalog_backup, "GRAPH ex:empty {}")
    assert verify(candidate, catalog_backup) == expected
    run(candidate, upgraded, "update", "-e", PREFIX + "DROP GRAPH ex:empty")
    assert not ask(candidate, upgraded, "GRAPH ex:empty {}")
    exported = root / "export.trig"
    run(candidate, live, "convert", "--to", "trig", "-o", exported)
    compact = root / "compact"
    run(candidate, compact, "load", exported)
    for store in (live, compact):
        assert verify(candidate, store) == expected
        run(candidate, store, "update", "-e", PREFIX + "DELETE DATA { ex:rex a ex:Dog }")
        assert not ask(candidate, store, INFERRED)
        assert ask(candidate, store, OWNER)
    for binary, saved, name in [(candidate, backup, "restore"), (previous, rollback, "previous")]:
        restored = root / name
        shutil.copytree(saved, restored)
        assert verify(binary, restored) == expected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bonto", type=Path, default=Path("./bonto"))
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        rehearse(Path(directory), (args.previous or args.bonto).resolve(), args.bonto.resolve())
    print("Restore, TriG compaction, retraction and rollback passed")
