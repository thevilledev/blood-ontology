# blood-ontology

An RDF / SPARQL / OWL RL stack written from first principles in [Blood](https://github.com/anomalyco/blood)
(pre-alpha; pinned to `0.0.28` in `workspace.blood`).

## Toolchain

```sh
curl -fsSLO https://raw.githubusercontent.com/anomalyco/blood/v0.0.28/tools/install/install.sh
sh install.sh --version 0.0.28
export PATH="$HOME/.blood/bin:$PATH"
git submodule update --init --depth 1   # W3C test suites in third_party/rdf-tests
blood pkg fetch                         # the Blood packages package.lock pins; once per machine
```

The installer drops the Blood agent skill at `~/.blood/toolchains/v0.0.28/share/skill/`
(`SKILL.md`, `references/{language,errors,traps}.md`). Read it before writing Blood.
`blood guide <topic>` and `blood map --sig 'std.text.*'` answer API questions offline.

## Workflow

```sh
blood test -k 'name' pkg/rdf/term_tests.blood   # inner loop
blood test                                      # everything
blood check && blood lint                       # finish gate, once at the end
```

Run commands from the repository root: conformance tests read fixtures by relative path.

## Layout

| Path | Package | Holds |
|---|---|---|
| `pkg/iri` | `iri` | RFC 3987 parsing, RFC 3986 reference resolution |
| `pkg/rdf` | `rdf` | terms, literals, quads, dictionary, graphs, datasets, isomorphism, XSD datatype checks |
| `pkg/rdf/io` | `rdf.io` | N-Triples, N-Quads, Turtle, TriG; RDF/XML reader |
| `pkg/rdf/store` | `rdf.store` | indexed quad store: pattern scans, counts, N-Quads snapshot |
| `pkg/sparql` | `sparql` | SPARQL 1.1 query and update: parser, algebra, evaluator, functions, result writers |
| `pkg/owlrl` | `owlrl` | OWL 2 RL reasoner: rule language, rule table, forward-chaining engine, consistency report |
| `pkg/pipeline` | `pipeline` | knowledge graph in memory, pipeline files, stages, consistency and explain text |
| `pkg/persist` | `persist` | the store directory: a graph kept in a `kv` database, read whole and saved as atomic batches |
| `pkg/endpoint` | `endpoint` | SPARQL Protocol and Graph Store Protocol as plain values (`answer`), and the `http.App` layer around it |
| `pkg/kgmcp` | `kgmcp` | the four read-only Model Context Protocol tools and their session |
| `apps/bonto` | `bonto` | the command-line tool: parse, convert, reason, query, update, explain, run, load, serve, mcp |
| `demo` | | railway ontology, data, queries and expected answers; `bonto run demo/pipeline.toml` |
| `third_party/rdf-tests` | (submodule) | W3C conformance suites, pinned |

## Docs

`README.md` is the front page; `CONTRIBUTING.md` has the workflow and where common changes go;
`docs/architecture.md` says how the packages fit together.

## Rules

- Everything semantic-web is implemented here against the W3C specs. Blood's own packages are
  used only for plumbing (regex, decimal, HTTP, TOML, MCP framing, the `kv` storage engine).
- Every package sets `caps`. Library packages take `caps: []`; only `pipeline`, `persist`, `endpoint`, `kgmcp`, tests and apps touch the host.
- Parsers handle untrusted input: return a typed failure with line and column, never trap.
- A name that arrives from outside an RDF parser (a URL parameter, a config key, a tool argument)
  is checked with `iri.is_writable` before it becomes a term; `iri.is_absolute` only looks for a scheme.
- Write `pub` or `priv` on every item. Tests go in a sibling `*_tests.blood`.
- Conformance numbers in `README.md` come from the test runner, not from hand edits.
- Commit subjects follow Conventional Commits (`feat(sparql): ...`, `fix`, `ci`, `docs`, `chore`),
  scoped by package. No session links in commits or pull requests.
- User-facing behaviour is documented in `docs/` (`cli.md`, `pipelines.md`, `reasoner.md`, `http.md`,
  `mcp.md`, `store.md`, `limits.md`). A change to a command, option, route, tool or limit updates
  its page in the same commit. Output shown in the docs is copied from a real run.
