# Sizing a local store

Start with a representative copy of your graph. Plan for the live graph, a second
copy during reasoning writes, query intermediates, and the closure. Durable HTTP
writes without reasoning stage the net changed quads for rollback.
Run the probe on an idle Linux host with Python 3 and GNU time installed.

```sh
python3 -B scripts/capacity.py 10000 100000 1000000
```

## Reference run

Blood 0.0.23, Linux x86-64 (Ubuntu 22.04, 8 virtual Intel Xeon CPUs, 31 GiB RAM,
Clang 17), commit 41ef4c2. Each synthetic dataset uses two named graphs, 100 group
keys and a 2 KiB literal every thousand statements. The server answers 20 indexed
join counts interleaved with 20 single-triple insert/delete pairs over HTTP.
Updates include rollback staging, the full save comparison and sync. This workload
uses one client and no reasoning. Timings are milliseconds. Peak RSS is in MiB.

| Quads | Load | Start | Query median / p95 | Write median / p95 | Load / server peak RSS | Restore + count |
|---:|---:|---:|---:|---:|---:|---:|
| 10,000 | 56 | 33 | 0.53 / 1.52 | 9 / 20 | 12 / 21 | 31 |
| 100,000 | 337 | 246 | 1.02 / 1.38 | 80 / 157 | 74 / 115 | 354 |
| 1,000,000 | 2820 | 3400 | 5.96 / 13.06 | 127 / 194 | 604 / 891 | 2067 |

Initial and final store file sizes were 504580 / 509787, 5103562 / 5108769 and
51995147 / 44990797 bytes respectively. Background compaction can shrink files.
Startup includes readiness polling. Restore copies a stopped store locally and
counts all triples with a fresh process. Filesystem caches may be warm.

For a pilot with this data shape, use provisional targets of 50 ms p95 reads,
250 ms p95 writes, 5 seconds for local restore and verification and a 2 GiB server
RSS budget. All three sizes met those targets in this run. Repeat under actual
load before setting service objectives. The million-quad result is the largest
point tested here. Long literals, high fan-out joins and rule expansion need
separate measurements.

The probe also loads 1,000 individuals under a ten-step subclass chain with reasoning.
In a separate run it produced 11,103 statements in 92 ms, refused a million-pair
join in 41 ms under the default row budget, and recomputed and saved a deletion
in 91 ms. It checks that 999 individuals still belong to the top class.
CI runs the small profile as a correctness check without timing thresholds.

Each durable HTTP save attempt emits a `bonto.save` record. The probe reports the
maximum number of quads staged for rollback, sorted for persistence and inspected
by the diff (net changes or both full indexes), plus median and p95 save time in milliseconds
including database open, batch sync and close. Each quad represents four 32-bit
IDs (16 logical bytes). Index, dictionary and allocator overhead are reflected
in process RSS. The counters measure logical records, not physical memory traffic.

## Fresh bulk import and indexed SPARQL

On Linux, reproduce a one-million-quad run with a 64 MiB process address
space limit and a fresh destination. Each subject has the same literal.

```sh
python3 - <<'PY'
with open("input.nq", "w") as out:
    for i in range(1_000_000):
        print(f'<urn:s{i}> <urn:p> "{"a" * 108}" <urn:g> .', file=out)
PY
/usr/bin/time -f '%e %M' prlimit --as=67108864 ./bonto bulk --store fresh input.nq
/usr/bin/time -f '%e %M' prlimit --as=67108864 ./bonto query --indexed --store fresh \
  -e 'SELECT ?o WHERE { GRAPH <urn:g> { <urn:s999999> <urn:p> ?o } }'
```

One run imported 137 MiB of input in 20.28 seconds with 27,904 KiB
peak RSS. The resulting store occupied 68 MiB. The indexed query peaked
at 6,144 KiB RSS. These measurements cover a single data shape with a
warm filesystem cache. Distinct literals increase disk space and point reads.
