# The store directory

A store directory keeps a graph on disk between commands.

```sh
bonto load --store kg demo/ontology.ttl demo/data.ttl --reason   # make the store, infer, keep both
bonto query --store kg -e 'SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }'
bonto update --store kg -e 'INSERT DATA { <http://example.org/a> a <http://example.org/B> }'
bonto serve --store kg --allow-update                            # every change is saved before the reply
```

General SPARQL, updates and `load` work on the whole graph in memory. For direct
reads of one subject, use [indexed reads](#indexed-reads).

## Upgrading from Blood 0.0.23

Blood 0.0.26 changed the underlying `kv` table format. The v4 reader
rejects v3 SSTables with `kv.Error.Corrupt`, even when the logical
`bonto-store` marker matches. Stop writers and keep an [offline backup](#offline-backup-restore-and-rollback)
with the previous binary. Use that binary on a copy to export the data,
then load it into a fresh directory with the new binary.

```sh
./bonto-old convert --store kg.restore --to trig -o kg.trig
./bonto load --store kg.new kg.trig
```

Record and recreate [empty graph names](#what-is-inside) separately.
Rebuild any lookup index with `./bonto index --store kg.new`. Verify
representative queries and explanations before switching traffic.
For rollback, use the old binary with its matching offline copy.

## Who writes

| Command | Writes to the store |
|---|---|
| `load` | yes, can create a store in a missing or empty directory |
| `bulk` | creates a new indexed store from one N-Triples or N-Quads file |
| `update` | yes |
| `index` | adds reverse IRI keys and a progress counter |
| `serve --allow-update` | yes, after each change and before the reply |
| everything else, and `serve` without `--allow-update` | no |

Files named next to `--store` on a command that only reads are read on top of the stored
graph and not kept.

## Bulk import

`bonto bulk --store DIR FILE` builds a new store in `DIR.importing` and
renames it to DIR after flushing and closing the database. Reserve both
paths exclusively and use a new name without a trailing slash. An interrupted
import can leave a staging directory. After confirming the importer has
stopped, discard that directory and retry. If DIR exists after a crash or a
directory sync error, verify its contents before deciding whether to retry.

Use LF or CRLF lines. Batches end after 1024 lines or at the first newline
after 64 KiB. The hard batch cap is 1 MiB. Reverse keys (including type and
length fields) must fit 65535 bytes. The importer retains extra reverse keys
for blank nodes and literals to deduplicate terms across batches. Duplicate
quads collapse and blank labels share one scope across the document.
The store is ready for `query --indexed` immediately.

## Indexed reads

`bonto index` scans dictionary ranges, committing up to 1024 terms at a time.
Each batch saves reverse IRI keys and the next term number together. The
dictionary only appends terms. After a crash or a write that extends it,
`bonto lookup` refuses an incomplete index until you rerun `index`. Deleting
quads requires no rebuild. Existing binaries can ignore these extra keys.

`lookup` resolves the graph, subject and optional predicate to disk IDs and
reads the matching prefix of the graph-subject-predicate-object index.
The longest indexed IRI is 65534 UTF-8 bytes. Longer IRIs are skipped during
indexing and rejected as lookup filters. Blank node subjects require SPARQL.
The row cap bounds statement count. Large literals, database log replay
and compaction can still require considerable memory.

## What you can rely on

- **A save is atomic.** It is one batch, synced to disk. After a crash or a power cut the
  store holds the graph from before the change or from after it, never part of one. The
  tests fail a simulated disk at every write of a save to check this.
- **Inferences stay current.** A store that holds inferred triples has the rules run again by
  every command that changes it, without `--reason`. The reasons behind them are not stored;
  `explain` works them out again.
- **A store is never overwritten blindly.** A process that finds the store changed under it
  refuses to save and says so. Start it again to pick up the changes.
- **Nothing else is turned into a store.** A directory that holds other files is refused.

## What to avoid

Use one writer. A generation conflict rejects the change with HTTP 409. Other save
errors return 503 because the batch may have committed before a close failed. In either
case the server refuses subsequent requests with 503. Stop it, resolve any storage
problem, reopen the store with `bonto query --store DIR` and check the affected statements
before deciding whether to repeat the operation. Restart to serve the recovered state.
A separate reader sees the snapshot it loaded at startup.

## What is inside

One `kv` database (Blood's log-structured key-value engine): the statements, a dictionary of
their terms, the prefixes, and a format marker with a generation number. The files are
`kv`'s own (`CURRENT`, `MANIFEST-*`, `wal-*.log`, `LOCK`); do not edit them.

The first save that retains an empty named graph upgrades `bonto-store-1` to
`bonto-store-2`. The format marker and empty graph names commit atomically
with the statements. Version 2 persists even after the last empty name is
dropped. Older binaries reject it. Upgrade a stopped copy and keep the original
with its binary for rollback. Restoring that pair discards subsequent writes.

A term stays in the dictionary after its last statement is removed. To compact a store,
write it out and load it into a new one (TriG keeps populated graphs and prefixes):

```sh
bonto convert --store kg --to trig -o kg.trig && bonto load --store kg2 kg.trig
```

Use a full directory backup to preserve empty names. Before file-based
compaction, record `SELECT ?g WHERE { GRAPH ?g {} FILTER NOT EXISTS { GRAPH ?g { ?s ?p ?o } } }`
and recreate each empty IRI graph with `CREATE GRAPH <IRI>` afterwards.

The layout is described at the top of [`pkg/persist/persist.blood`](../pkg/persist/persist.blood).

## Offline backup, restore and rollback

1. Stop all processes using the directory. Record the binary version or commit, pipeline
   and rule files, and expected answers to representative queries and explanations.
   Keep that binary with the backup.
2. Copy the complete directory to a fresh location, including the manifest and logs.
   For example, with new destination names, run `cp -a kg kg.backup` and then
   `cp -a kg.backup kg.restore`. Keep the backup offline and test only the restore.
3. For an [upgrade from Blood 0.0.23](#upgrading-from-blood-0023), export and
   reload first and use `kg.new` for the checks below. For compatible formats,
   open the copy with the candidate binary. Run `bonto query --store kg.restore -e
   'SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }'` and compare the saved checks,
   including named graphs and inferred facts. Test a write and restart on a disposable
   copy. Use a fresh verified restore for cutover.
4. If verification fails, stop the candidate and switch back to the previous binary and
   a fresh copy of its matching backup. Preserve the failed store separately. Reconcile
   writes made since the backup before accepting new traffic.

Run `python3 scripts/recovery.py --previous /path/to/old/bonto --bonto ./bonto` to
exercise this procedure with disposable data. The check also exports TriG, reloads it
and verifies a blank node shared across graphs, prefix-based explanations and
retraction after deleting a premise. Keep external rule files separately.

## In-memory edits

`Store.begin_edit()` starts a private write under the caller's exclusive lock.
It returns false for nested edits. Use `commit_edit()` to keep the changes or
`rollback_edit()` to restore the indexes and dictionary. Term IDs created inside
an aborted edit expire with it. Keep the dictionary attached throughout an edit.
`snapshot()` copies the last committed state, even during an edit. Readers can
retain that independent copy after releasing the lock. Each explicit snapshot
costs memory proportional to the store.

Ordinary durable HTTP changes hold the lock through save and use this undo log.
Reasoning writes also replace the previous report and retain a full rollback copy.

Use `Synced.save_edit(mut st, prefixes)` with the same store passed to open and
an active edit. Success commits the edit. On failure roll back and reopen before
retrying. The writer applies net quad changes to its baseline only after batch
and close succeed. The generation check still protects against stale writers.
Standalone `save` compares the full indexes. An edit following direct changes
(such as extra input files loaded at startup) also compares the full indexes
once. Both paths keep the same on-disk format. CLI updates still load the
entire store before beginning their edit.

Each durable save reopens the database and replays its active write-ahead
log. At 64 KiB of buffered records the engine flushes before appending the
next batch. This reduces repeated replay work for small edits at the cost
of more frequent flushes and compactions. An atomic batch can exceed
the threshold. Saves flush batches of 128 KiB or more immediately after
commit so the next open avoids replaying a large load. This adds work to
the load itself. If that flush fails, reopen and verify the committed data
before retrying.

New terms still extend the dictionary even if a later edit
removes every statement using them.
