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
| M6 OWL 2 RL reasoner | planned |
| M7 Pipeline, `bonto` CLI, demo ontology | planned |
| M8 SPARQL HTTP endpoint | planned |
| M9 MCP server | planned |
| M10 Persistent store on `kv` | planned |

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

The two evaluation rows run a second time with every optimization switched off, and a
randomized test checks that the optimizer never changes an answer.

Not run: the SPARQL 1.1 `entailment`, `service`, `protocol`, `service-description`,
`http-rdf-update` and `graph-store-protocol` directories.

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
  no connections itself.
- The Turtle writer does not fold collections or blank nodes into `( )` and `[ ]`.

## Build and test

See [CLAUDE.md](CLAUDE.md) for the toolchain install, then:

```sh
blood test
blood check && blood lint
```
