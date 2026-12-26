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
| M4 SPARQL 1.1 Query | planned |
| M5 SPARQL 1.1 Update | planned |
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

## Build and test

See [CLAUDE.md](CLAUDE.md) for the toolchain install, then:

```sh
blood test
blood check && blood lint
```
