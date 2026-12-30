# blood-ontology

[![ci](https://github.com/thevilledev/blood-ontology/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/thevilledev/blood-ontology/actions/workflows/ci.yml)

An RDF, SPARQL 1.1 and OWL 2 RL engine written from first principles in
[Blood](https://github.com/anomalyco/blood), with one command-line tool on top: `bonto`.

- **Read and write RDF**: N-Triples, N-Quads, Turtle, TriG; RDF/XML is read only.
- **Query and change it**: SPARQL 1.1 Query and Update, with results as TSV, CSV, JSON or XML.
- **Reason over it**: the OWL 2 RL rules, a report of contradictions, and an answer to
  "why does this triple hold?".
- **Build a knowledge graph as a pipeline**: sources, updates, rules, and questions whose
  answers are checked on every run.
- **Use it from elsewhere**: a SPARQL endpoint over HTTP, read-only tools for AI assistants
  (Model Context Protocol), and a store directory that keeps the graph on disk.

Every semantic-web layer is implemented here against the W3C specifications. Blood's own
packages are used only for plumbing: regex, decimal, XML tokens, HTTP, TOML, MCP framing and
the `kv` storage engine.

> Blood is early pre-alpha, and so is this. The toolchain is pinned to `0.0.28`.

## Install

```sh
# 1. The Blood toolchain, pinned
curl -fsSLO https://raw.githubusercontent.com/anomalyco/blood/v0.0.28/tools/install/install.sh
sh install.sh --version 0.0.28
export PATH="$HOME/.blood/bin:$PATH"

# 2. This repository and the Blood packages it pins
git clone https://github.com/thevilledev/blood-ontology && cd blood-ontology
blood pkg fetch

# 3. One binary
blood build bonto.main -o bonto
```

CI builds and tests on Ubuntu 24.04. To run the tests as well, see
[CONTRIBUTING.md](CONTRIBUTING.md).

## A five-minute tour

Save two statements as `pets.ttl`:

```turtle
@prefix : <http://example.org/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

:Dog rdfs:subClassOf :Animal .
:rex a :Dog .
```

Ask which animals there are. Nothing says outright that rex is one, so the first answer is
empty; with `--reason` the rules run first:

```console
$ ./bonto query pets.ttl -e 'SELECT ?x WHERE { ?x a <http://example.org/Animal> }'
?x
$ ./bonto query pets.ttl --reason -e 'SELECT ?x WHERE { ?x a <http://example.org/Animal> }'
?x
<http://example.org/rex>
```

Ask why:

```console
$ ./bonto explain pets.ttl -t ':rex a :Animal'
:rex a :Animal   [cax-sco]
  :Dog rdfs:subClassOf :Animal   [stated]
  :rex a :Dog   [stated]
```

Then try the larger example, a railway ontology with fifteen checked answers and one
contradiction left in on purpose ([walkthrough](demo/README.md)):

```sh
./bonto run demo/pipeline.toml           # ends with: 15 of 15 checks passed
./bonto serve -p demo/pipeline.toml      # http://127.0.0.1:3030/sparql
```

## Commands

| Command | Does |
|---|---|
| `bonto parse FILE...` | checks RDF files and counts their statements |
| `bonto convert FILE... --to FORMAT` | rewrites RDF as `nt`, `nq`, `ttl` or `trig` |
| `bonto reason FILE...` | runs the OWL 2 RL rules and writes what follows |
| `bonto query FILE... -e QUERY` | answers a SPARQL query |
| `bonto update FILE... -e UPDATE` | applies a SPARQL update |
| `bonto explain FILE... -t TRIPLE` | shows the rules and stated triples behind an inferred triple |
| `bonto run PIPELINE.toml` | runs a pipeline and checks its expected answers |
| `bonto bulk --store DIR FILE` | streams one .nt or .nq file into a new indexed store |
| `bonto load --store DIR FILE...` | adds files to a graph kept on disk |
| `bonto serve FILE...` | serves the graph over HTTP on this machine |
| `bonto mcp FILE...` | offers the graph to an AI assistant as read-only tools |

Wherever a command takes files it also takes `-p PIPELINE.toml` or `--store DIR`.
`bonto COMMAND --help` lists the options; [docs/cli.md](docs/cli.md) has all of them in one place.

## Documentation

| Read | For |
|---|---|
| [docs/cli.md](docs/cli.md) | every command and option, formats, exit codes |
| [docs/pipelines.md](docs/pipelines.md) | the pipeline file |
| [docs/reasoner.md](docs/reasoner.md) | what is inferred, contradictions, explanations, writing your own rules |
| [docs/http.md](docs/http.md) | the SPARQL endpoint: routes, content types, status codes |
| [docs/mcp.md](docs/mcp.md) | the MCP server and its four tools |
| [docs/store.md](docs/store.md) | the store directory: what is saved, when, and what survives a crash |
| [docs/limits.md](docs/limits.md) | what is not supported, and where behaviour departs from the specifications |
| [docs/architecture.md](docs/architecture.md) | how the packages fit together, and using them from Blood code |
| [CONTRIBUTING.md](CONTRIBUTING.md) | setting up, running tests, conventions, where to make common changes |
| [demo/README.md](demo/README.md) | the railway example, question by question |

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

Not run: the SPARQL 1.1 `service`, `protocol`, `service-description`, `http-rdf-update` and
`graph-store-protocol` directories. The HTTP endpoint has its own tests instead.

## Limits worth knowing

- **General SPARQL and updates require the graph in memory.** [Indexed subject lookups](docs/store.md#indexed-reads)
  can read selected statements directly from disk.
- **Nothing is fetched over the network.** `LOAD` reads local files, and `SERVICE` is parsed
  but not evaluated.
- **The HTTP endpoint is for this machine.** It binds to `127.0.0.1`, has no authentication
  and no TLS, defaults to one worker with optional concurrent SPARQL reads, and limits rows, logical work and response bytes.
- **Whole numbers and decimals hold about 28 digits.** Past that an expression is an error,
  never a wrong answer.

[docs/limits.md](docs/limits.md) has the full list.

## Repository layout

| Path | Holds |
|---|---|
| `pkg/iri` | IRI parsing and reference resolution |
| `pkg/rdf` | terms, the term dictionary, quads, datasets, isomorphism, XSD datatypes |
| `pkg/rdf/io` | readers and writers for the RDF syntaxes |
| `pkg/rdf/store` | the indexed quad store |
| `pkg/sparql` | SPARQL 1.1 Query and Update |
| `pkg/owlrl` | the OWL 2 RL reasoner |
| `pkg/pipeline` | a knowledge graph in memory, and pipeline files |
| `pkg/persist` | the store directory |
| `pkg/endpoint` | the HTTP endpoint |
| `pkg/kgmcp` | the MCP tools |
| `apps/bonto` | the command-line tool |
| `demo` | the railway example |
| `third_party/rdf-tests` | the W3C test suites, as a pinned submodule |

[docs/architecture.md](docs/architecture.md) says how they depend on each other.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) covers the setup, the test commands and the conventions.
The short version:

```sh
git submodule update --init --depth 1    # the W3C suites the tests read
blood test                               # everything
blood check && blood lint                # the finish gate
```

## License

[Apache License 2.0](LICENSE).

The W3C test suites under `third_party/rdf-tests` are a separate project with
[their own licence](https://github.com/w3c/rdf-tests/blob/main/LICENSE.md); they are used by the
tests and are not part of the built binary.
