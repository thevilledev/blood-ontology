# The `bonto` command line

```
bonto <COMMAND> [OPTIONS] [FILE]...
```

`bonto --help` lists the commands, `bonto COMMAND --help` the options of one, and
`bonto --version` prints the version.

## Where the graph comes from

Every command except `run`, `bulk`, `index` and `lookup` works on one graph, put together from up to three places, in
this order:

| Option | Adds |
|---|---|
| `--store DIR` | the graph kept in a [store directory](store.md) |
| `-p`, `--pipeline TOML` | the graph a [pipeline file](pipelines.md) describes: its sources, updates and reasoning |
| `FILE...` | RDF files, read by extension: `.nt`, `.nq`, `.ttl`, `.trig`, `.rdf`, `.owl` |

At least one is needed. `--base IRI` sets the base for relative IRIs in files; without it
each file's own `file:` IRI is the base.

## Commands

### `parse`

Checks RDF files and counts their statements. A file that does not parse is reported as
`path:line:column: reason` and the exit status is 1.

```console
$ bonto parse pets.ttl
pets.ttl: 2 statements
```

### `convert`

Reads RDF and writes it in another syntax.

| Option | Meaning |
|---|---|
| `--to FORMAT` | `nt`, `nq`, `ttl` or `trig`. Default: from the extension of `--output`, else `nq` |
| `-o`, `--output PATH` | write here instead of standard output |

### `reason`

Runs the OWL 2 RL rules and writes what follows. See [reasoner.md](reasoner.md).

| Option | Meaning |
|---|---|
| `--part PART` | what to write: `inferred` (default), `stated` or `all` |
| `--rules FILE` | a file of extra rules, one a line; repeatable |
| `--max-inferred N` | give up once more than N triples are inferred; 0, the default, is no limit |
| `--strict` | exit with status 1 when the data holds a contradiction |
| `--to FORMAT` | `nt`, `nq`, `ttl` or `trig`. Default: from `--output`, else `ttl`, or `nq` for `all` |
| `-o`, `--output PATH` | write here instead of standard output |

Contradictions are reported on standard error, so standard output is only RDF; consistent
data prints nothing there. `ttl` and `nt` hold one graph, so `--part stated` and `--part all`
need `nq` or `trig`.

### `query`

Answers a SPARQL query. `SELECT` and `ASK` give a table or a truth value; `CONSTRUCT` and
`DESCRIBE` give a graph.

| Option | Meaning |
|---|---|
| `-e`, `--query TEXT` | the query itself |
| `-f`, `--file PATH` | a file holding the query |
| `--reason` | run the OWL 2 RL rules first, so inferred triples answer too |
| `--format FORMAT` | `tsv` (default), `csv`, `json` or `xml` for a table; `ttl` (default) or `nt` for a graph |
| `-o`, `--output PATH` | write here instead of standard output |

A query sees every graph: the default graph of a query is the union of all graphs unless
the query says `FROM`.

### `update`

Applies a SPARQL update request. The request applies whole or not at all.

| Option | Meaning |
|---|---|
| `-e`, `--update TEXT` | the update request itself |
| `-f`, `--file PATH` | a file holding the update request |
| `--to FORMAT` | `nt`, `nq`, `ttl` or `trig`. Default: from `--output`, else `nq` |
| `-o`, `--output PATH` | write the resulting graph here |

Without `--store` the resulting graph is written out. With `--store` it is saved to the
store, and written out as well only when `--to` or `--output` is given.

`LOAD <iri>` reads local files named by a `file:` IRI. Nothing is fetched over the network.

### `explain`

Shows how a triple was inferred: the rule that gave it and the triples that rule matched,
down to stated triples.

| Option | Meaning |
|---|---|
| `-t`, `--triple TRIPLE` | the triple, written the Turtle way: `':rex a :Dog'` |

Prefixes declared by the loaded files can be used in the triple, as can `rdf:`, `rdfs:`,
`owl:` and `xsd:`.

### `run`

Runs a [pipeline file](pipelines.md) and checks its expected answers. Exits with status 1 if
a check fails.

| Option | Meaning |
|---|---|
| `--bless` | write expected answers that are missing or different from the actual ones |

### `bulk`

```sh
bonto bulk --store kg-new statements.nq
```

Stream one regular file (`.nt` or `.nq`, no symlink) to a new indexed
directory. Keep the file unchanged during import. For adding to an existing
store, reasoning or other formats, use `load`. See [bulk import limits and
recovery](store.md#bulk-import).

### Indexed SPARQL

After running `bonto index`, use a single fixed graph and IRI subject:

```sh
bonto query --indexed --store kg -e 'SELECT ?o WHERE { GRAPH <urn:g> { <urn:s> <urn:p> ?o } }'
```

`--indexed` accepts simple SELECT or ASK with one triple inside GRAPH or
one FROM IRI and a bare triple. The predicate can be an IRI or variable.
It rejects more than 1000 candidate statements before object filtering
or LIMIT, stale indexes, other query shapes, extra input sources and reasoning.
Omit the flag for ordinary evaluation including union-default semantics.

### `index` and `lookup`

```sh
bonto index --store kg
bonto lookup --store kg --subject http://example.org/a
```

Run `index` on an existing store before the first lookup and after writes
that introduce terms. Rerunning it resumes at the first unindexed term.
Both commands take the store lock. Stop the server first.

`lookup` writes matching statements as N-Quads. Supply an absolute IRI for
`--subject`. Use `--graph IRI` for a named graph (default is the default graph)
and `--predicate IRI` to narrow the match. No matches produce empty output.
`--limit N` rejects the whole result if more than N statements match
(default 1000). See [index limits](store.md#indexed-reads).

### `load`

Adds RDF files, or a pipeline's graph, to a [store directory](store.md), making the store if
the directory is missing or empty. Needs `--store DIR`.

| Option | Meaning |
|---|---|
| `--graph IRI` | put the files' default graph into this named graph |
| `--reason` | run the OWL 2 RL rules and keep what follows in the store |

### `serve`

Serves the graph over HTTP on `127.0.0.1`. See [http.md](http.md).

| Option | Meaning |
|---|---|
| `--port PORT` | the port to listen on; default 3030 |
| `--workers N` | default 1 (serial). Use 2–32 for [concurrent SPARQL reads](http.md#concurrent-reads), subject to the runtime worker limit |
| `--allow-update` | accept SPARQL updates and graph writes; without it the server is read-only |
| `--reason` | run the OWL 2 RL rules, and again after each change |
| `--max-work N` | SPARQL evaluation units per request, default 10000000, 0 for unlimited |
| `--max-inferred N` | inferred statements per run, default 1000000, 0 removes the service cap. A stricter pipeline limit wins |
| `--max-rows N` | refuse a query whose work passes N rows; default 1000000, 0 for no limit |
| `--max-bytes BYTES` | largest query or graph response, default 8388608, 0 for unlimited |
| `--max-body BYTES` | the largest request body accepted; default 8388608 |

### `mcp`

Offers the graph to an AI assistant as read-only tools, speaking the Model Context Protocol
on standard input and output. See [mcp.md](mcp.md).

| Option | Meaning |
|---|---|
| `--reason` | run the OWL 2 RL rules first |
| `--max-work N` | SPARQL evaluation units per request, default 10000000, 0 for unlimited |
| `--max-inferred N` | inferred statements per run, default 1000000, 0 removes the service cap. A stricter pipeline limit wins |
| `--max-rows N` | refuse a query whose work passes N rows; default 100000, 0 for no limit |
| `--max-bytes BYTES` | refuse to send an answer longer than this; default 262144, 0 for no limit |

`CREATE GRAPH` registers an empty graph. `CLEAR` and deleting the last
statement keep its name. `DROP` removes it. Missing named graphs cause
`CLEAR` and `DROP` to fail, as do missing sources for `ADD`, `COPY` and
`MOVE`. Use `SILENT` to skip those errors. See [store upgrades](store.md#what-is-inside).

## Formats

| Name | Syntax | Read | Written |
|---|---|---|---|
| `nt` | N-Triples | yes | yes |
| `nq` | N-Quads | yes | yes |
| `ttl` | Turtle | yes | yes |
| `trig` | TriG | yes | yes |
| `.rdf`, `.owl` | RDF/XML | yes | no |
| `tsv`, `csv`, `json`, `xml` | SPARQL results | no | yes |

## Exit status

| Status | Means |
|---|---|
| 0 | done |
| 1 | the work failed: a file did not parse, a query was wrong, a pipeline check failed, `--strict` found a contradiction. The reason is on standard error, starting `bonto:` |
| 2 | the command line was wrong: an unknown command or option, a missing value |

Results go to standard output and everything else to standard error, so output can be piped.
