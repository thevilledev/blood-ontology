# blood-ontology

An RDF, SPARQL and OWL RL pipeline and knowledge graph engine, written from first principles in
[Blood](https://github.com/anomalyco/blood).

> Blood is early pre-alpha, and so is this. The toolchain is pinned to `0.0.23`.

## Status

| Milestone | State |
|---|---|
| M0 Workspace, toolchain pin, W3C suites | done |
| M1 RDF model, N-Triples, N-Quads, isomorphism | done |
| M2 Turtle, TriG | done |
| M3 Indexed quad store | done |
| M4 SPARQL 1.1 Query, result formats, RDF/XML reader | done |
| M5 SPARQL 1.1 Update | done |
| M6 OWL 2 RL reasoner | done |
| M7 Pipeline, `bonto` CLI, demo ontology | done |
| M8 SPARQL HTTP endpoint | done |
| M9 MCP server | done |
| M10 Persistent store on `kv` | done |

## Quick start

```sh
blood build bonto.main -o bonto       # one binary
./bonto run demo/pipeline.toml        # build the demo graph and check its 15 expected answers
./bonto query -p demo/pipeline.toml -f demo/queries/serves.rq
./bonto explain -p demo/pipeline.toml -t ':Stockholm a :Operator'
./bonto serve -p demo/pipeline.toml   # http://127.0.0.1:3030/sparql
```

| Command | Does |
|---|---|
| `bonto parse FILE...` | checks RDF files and counts their statements |
| `bonto convert FILE... --to FORMAT` | rewrites RDF as `nt`, `nq`, `ttl` or `trig` |
| `bonto reason FILE...` | runs the OWL 2 RL rules and writes what follows; `--strict` fails on a contradiction |
| `bonto query FILE... -e QUERY` | answers a SPARQL query as `tsv`, `csv`, `json` or `xml`; `--reason` infers first |
| `bonto update FILE... -e UPDATE` | applies a SPARQL update and writes the result |
| `bonto explain FILE... -t TRIPLE` | shows the rules and stated triples behind an inferred triple |
| `bonto run PIPELINE.toml` | runs a pipeline; exits 1 if a check fails; `--bless` writes the expected answers |
| `bonto load --store DIR FILE...` | adds files, or a pipeline's graph, to a store directory; `--reason` keeps what follows |
| `bonto serve FILE...` | serves the graph over HTTP on this machine; read-only unless `--allow-update` |
| `bonto mcp FILE...` | offers the graph to an AI assistant as read-only tools (Model Context Protocol, stdio) |

Every command that takes files also takes `-p PIPELINE.toml` to work on a pipeline's graph
and `--store DIR` to start from a graph kept on disk.
Files are read by extension: `.nt`, `.nq`, `.ttl`, `.trig`, `.rdf`, `.owl`.

### Pipeline files

A pipeline is a TOML file. Its paths are relative to it and may not leave its directory.

```toml
name = "railway demo"

[[source]]                         # one or more, loaded in order
path = "ontology.ttl"
graph = "http://example.org/rail/ontology"   # optional: default graph when left out

[[update]]                         # optional: SPARQL updates applied after loading
path = "updates/names-to-labels.ru"

[reason]                           # optional: the rules run unless profile = "none"
profile = "owlrl"
rules = ["rules/airport-link.rules"]         # extra rules, one a line
max_inferred = 100000
report = "expected/consistency.txt"          # the consistency report the data must give

[[check]]                          # a competency question
name = "cities each line serves"
query = "queries/serves.rq"
expect = "expected/serves.tsv"     # compared byte for byte; the extension picks the format
stated = true                      # optional: ask before the rules run

[[export]]
path = "out/railway.nq"
part = "all"                       # all, stated, inferred or default; or graph = "<iri>"
```

Without a `report`, any contradiction fails the run. A key the reader does not know is an
error. [`demo/`](demo/README.md) walks through a complete example.

### The store directory

```sh
./bonto load --store kg demo/ontology.ttl demo/data.ttl --reason   # make the store, infer, keep both
./bonto query --store kg -e 'SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }'
./bonto update --store kg -e 'INSERT DATA { <http://example.org/a> a <http://example.org/B> }'
./bonto serve --store kg --allow-update                           # every change is saved before the reply
```

A store directory is a `kv` database (Blood's log-structured key-value engine) holding the
statements, their terms, and the prefixes. It is a durable copy of the graph, not a query
engine: a command reads the whole store into memory, works there, and writes back what changed.

- `load`, `update` and `serve --allow-update` write to the store. Every other command only
  reads it, and files named next to `--store` are then read on top without being kept.
- Only `load` makes a store, and only in a directory that is missing or empty.
- A save is one atomic batch, synced to disk: after a crash the store holds the graph from
  before the change or from after it. The tests cut a save short at every disk write.
- A store that holds inferred triples keeps them current: commands that change it run the
  rules again without `--reason`. Reasons for `explain` are not stored; they are worked out
  again when asked for.
- Two processes must not write to one store. A process that finds the store changed under it
  refuses to save, and says so, rather than overwrite; start it again to pick up the changes.

### The HTTP endpoint

`bonto serve` listens on `127.0.0.1` only (`--port`, default 3030) and holds the graph in
memory; nothing is written back to the files it was loaded from.

| Request | Does |
|---|---|
| `GET /sparql?query=...`, or `POST /sparql` with a form or an `application/sparql-query` body | answers a query ([SPARQL 1.1 Protocol](https://www.w3.org/TR/sparql11-protocol/)) |
| `GET /sparql` | describes the service in Turtle |
| `POST /update` with a form or an `application/sparql-update` body | applies an update |
| `GET /data?default`, `GET /data?graph=IRI` | reads one graph ([Graph Store Protocol](https://www.w3.org/TR/sparql11-http-rdf-update/)) |
| `PUT`, `POST`, `DELETE` on `/data?...` | replaces, adds to or deletes one graph |

```sh
curl -G http://127.0.0.1:3030/sparql -H 'Accept: text/csv' \
     --data-urlencode 'query=SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }'
```

- Tables come back as `application/sparql-results+json` (the default), `application/sparql-results+xml`,
  `text/csv` or `text/tab-separated-values`; graphs as `text/turtle` (the default) or
  `application/n-triples`. The `Accept` header chooses, with `q` values honoured.
- `default-graph-uri` and `named-graph-uri` parameters replace the query's own `FROM`.
  Without either, a query sees every graph.
- Updates and graph writes answer 403 unless the server was started with `--allow-update`.
  An update request applies whole or not at all.
- With `--reason`, or over a pipeline that reasons, the rules run again after every change,
  the pipeline's own rule files included. The graph of inferred triples cannot be written by hand.
- `--max-rows N` (default one million) refuses a query once its work passes N rows, counting
  intermediate rows, not only the answer. `--max-body BYTES` (default 8 MiB) bounds a request body.
- Status codes: 400 for a malformed request or query, with `line:column: reason` as the body;
  403 read-only; 404 no such graph; 405, 406, 415 for a wrong method, `Accept` or
  `Content-Type`; 500 for a well-formed request that was refused, such as one over the row limit.

### The MCP server

`bonto mcp` speaks the [Model Context Protocol](https://modelcontextprotocol.io) on standard
input and output, so an assistant can explore the graph. A client starts it as a command:

```json
{ "mcpServers": { "railway": { "command": "/path/to/bonto", "args": ["mcp", "-p", "/path/to/demo/pipeline.toml"] } } }
```

| Tool | Answers |
|---|---|
| `schema_summary` | statement counts, graphs, prefixes ready to paste into a query, classes and properties by use (in all, and stated), and the consistency report |
| `sparql_query` | a SELECT, ASK, CONSTRUCT or DESCRIBE query, as `tsv` (default for tables), `csv`, `json`, `xml`, `ttl` (default for graphs) or `nt` |
| `describe` | what the graph says about one resource, as Turtle, and which properties point at it |
| `explain_inference` | the rules and stated triples behind an inferred triple |

- Every tool only reads. An update sent to `sparql_query` is a syntax error, and the server
  opens no files and no connections after it has loaded the graph.
- `--reason` runs the rules first (a pipeline that reasons already has). Without it nothing
  is inferred and `explain_inference` says so.
- `--max-rows N` (default 100000) bounds a query's work as it does for `serve`. An answer over
  `--max-bytes` (default 256 KiB) is refused with a hint to ask for less, never cut short.
- In `schema_summary`, terms of the RDF, RDFS, OWL and XSD vocabularies are not counted as
  subjects: the rules infer many facts about them that say nothing about the data.

## Conformance

Each row is a test that fails unless every case in the W3C manifest has the right outcome.
Run them with `blood test --tag w3c`.

| Suite | Cases | Passing |
|---|---|---|
| RDF 1.1 N-Triples syntax | 70 | 70 |
| RDF 1.1 N-Quads syntax | 87 | 87 |
| RDF 1.1 Turtle syntax and evaluation | 313 | 313 |
| RDF 1.1 TriG syntax and evaluation | 357 | 357 |
| RDF 1.1 RDF/XML syntax and evaluation | 166 | 166 |
| SPARQL 1.0 syntax (`syntax-sparql1` to `5`) | 199 | 199 |
| SPARQL 1.1 query syntax | 97 | 97 |
| SPARQL 1.1 federation syntax | 3 | 3 |
| SPARQL 1.0 query evaluation (23 directories) | 255 | 255 |
| SPARQL 1.1 query evaluation and result formats (14 directories) | 258 | 258 |
| SPARQL 1.1 update syntax | 55 | 55 |
| SPARQL 1.1 update evaluation (11 directories) | 94 | 94 |
| SPARQL 1.1 entailment, answered by OWL 2 RL reasoning | 70 | 43 |

The entailment row is not a full pass, and cannot be with rules alone. Of the 27 cases not
answered, 19 are marked by the suite for OWL 2 DL only, 4 need RIF rule sets, 3 need RDF or
RDFS entailment that OWL 2 RL does not include, and 1 writes a class expression in the query.
The test fails if any case changes sides.

The two evaluation rows run a second time with every optimization switched off, and a
randomized test checks that the optimizer never changes an answer.

Not run: the SPARQL 1.1 `entailment`, `service`, `protocol`, `service-description`,
`http-rdf-update` and `graph-store-protocol` directories.

## The reasoner

`owlrl.materialize` runs the OWL 2 RL/RDF rules (OWL 2 Profiles, section 4.3) forward until
nothing new follows. Inferred triples go to a named graph of their own; the data is not
touched. Contradictions are reported with the triples that make them, not raised as errors.
Each rule has a test with data it must fire on and data one step away that it must not.

Where it departs from the rule tables:

- eq-ref is not applied to every term. `x owl:sameAs x` is inferred only for an `x` that is
  the same as some other term.
- A triple RDF cannot state is not inferred: one with a literal as subject, or with a
  predicate that is not an IRI. So dt-type2, dt-eq and dt-diff add no triples. Two literals a
  rule makes equal are compared by value instead, and different values are a contradiction.
- The rules over lists (`owl:intersectionOf`, `owl:propertyChainAxiom`, `owl:hasKey` and the
  rest) read a list from stated triples only, and cls-int1, prp-spo2 and prp-key take lists
  of at most 28 members. Longer ones are named in the report, not silently dropped.
- Literals are checked against the OWL 2 RL datatypes except `rdf:XMLLiteral` and
  `rdf:PlainLiteral`.

## Known limits

- `xsd:integer` and `xsd:decimal` values are 96-bit decimals (about 28 digits). Arithmetic
  past that is an expression error, not a wrong answer.
- `REGEX` and `REPLACE` use the syntax of Blood's `regex` package, which is close to but not
  the same as XPath's. The flags `i`, `s`, `m`, `x` and `q` are supported.
- `SERVICE` parses but is not evaluated: `SERVICE SILENT` contributes nothing and plain
  `SERVICE` is an error.
- A query may nest 256 levels deep, counting chained operators, and its plan may be 256
  operators deep. Longer ones are refused with an error.
- A graph exists exactly while it holds a triple. `CREATE` of a new graph does nothing, and
  `DROP`, `CLEAR`, `COPY`, `MOVE` and `ADD` of a graph with no triples succeed without `SILENT`.
- `LOAD` reads only documents the caller hands to the engine; the engine opens no files and
  no connections itself. `bonto` and pipelines hand it local files named by `file:` IRI;
  nothing is fetched over the network.
- The Turtle writer does not fold collections or blank nodes into `( )` and `[ ]`.
- The store directory is persistence, not scale: the graph has to fit in memory, and each save
  compares the whole graph with what was last written. A term stays on disk after its last
  statement is removed.
- The HTTP endpoint answers one request at a time and has no time limit on a query; the row
  limit is what bounds the work. It has no authentication and no TLS, which is why it binds
  to this machine only. `LOAD` fetches nothing, and the protocol's `using-graph-uri`
  parameters are refused: write `USING` in the update.

## Build and test

See [CLAUDE.md](CLAUDE.md) for the toolchain install, then:

```sh
blood test
blood check && blood lint
```
