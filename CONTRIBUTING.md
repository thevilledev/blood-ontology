# Contributing

## Set up

```sh
# The Blood toolchain, pinned to the version in workspace.blood
curl -fsSLO https://raw.githubusercontent.com/anomalyco/blood/v0.0.23/tools/install/install.sh
sh install.sh --version 0.0.23
export PATH="$HOME/.blood/bin:$PATH"

git clone --recurse-submodules --shallow-submodules https://github.com/thevilledev/blood-ontology
cd blood-ontology
blood pkg fetch            # the Blood packages package.lock pins; once per machine
```

In an existing clone, `git submodule update --init --depth 1` fetches the W3C test suites
into `third_party/rdf-tests`. The tests need them; building `bonto` does not.

New to Blood? The installer puts a language guide at
`~/.blood/toolchains/v0.0.23/share/skill/` (`SKILL.md` and `references/`). `blood guide <topic>`
and `blood map --sig 'std.text.*'` answer API questions offline.

## Everyday commands

Run everything from the repository root: the conformance tests read fixtures by relative path.

| To | Run |
|---|---|
| run one test by name | `blood test -k 'isomorph' pkg/rdf` |
| run one package's tests | `blood test pkg/sparql` |
| run everything | `blood test` |
| run the W3C suites | `blood test --tag w3c` |
| fuzz the fuzzable tests for a minute | `blood test --fuzz 60s pkg/rdf/io` |
| type-check without running | `blood check`, or `blood check pkg/sparql` |
| lint | `blood lint` |
| build the binary | `blood build bonto.main -o bonto` |
| run the demo | `./bonto run demo/pipeline.toml` |

Before pushing, the same gate CI runs:

```sh
blood check && blood lint && blood test
blood build bonto.main -o bonto && ./bonto run demo/pipeline.toml
```

## Tests

Tests live next to the code in `*_tests.blood` and are named by what they check, as a
sentence: `test "a failed request leaves the store unchanged"`.

| Kind | Where | What it is |
|---|---|---|
| unit | every `*_tests.blood` | pinned inputs and exact expected outputs |
| conformance | `w3c_*_tests.blood`, tagged `@tag("w3c")` | walks a W3C manifest; fails unless every case has the right outcome |
| randomized | `property_tests.blood` and others | compares against a simple model: a brute-force scan, an unoptimized plan, a from-scratch run |
| fuzz | tests with a `(seed: u64, mut random: std.Tape)` parameter | arbitrary input must be handled or refused, never trap |
| simulated disk | `pkg/persist/persist_tests.blood` | fails the disk at every write of a save and cuts the power |

What a change needs:

- **A parser change**: a case that parses and one that is refused with the right line and
  column. Parsers take untrusted input and never trap.
- **A reasoner rule**: data it must fire on and data one step away that it must not.
- **A bug fix**: a test that fails without the fix.
- **A number in the README's conformance table**: it comes from the test runner. If a suite's
  count changes, change the test's expected count and the table together.

## Conventions

- Write `pub` or `priv` on every item.
- Library packages keep `caps: []`. Only `pipeline`, `persist`, `endpoint`, `kgmcp`, tests and
  apps touch the host; pass in what a library needs (a clock value, a document's text).
- Semantic-web behaviour is implemented here against the W3C specifications. Blood's own
  packages are for plumbing only.
- A name from outside an RDF parser (a URL parameter, a config key, a tool argument) is
  checked with `iri.is_writable` before it becomes a term.
- Doc comments (`///`) say what an item is for and what a caller can rely on.
- Errors a user sees name the file, line and column where there is one, and say what to do
  when that is not obvious.

## Where to make common changes

| To add | Change |
|---|---|
| a SPARQL function | the `Func` enum in `pkg/sparql/ast.blood`; its name and arity in `BUILTINS` in `pkg/sparql/parse_expr.blood`; its evaluation in `pkg/sparql/expr.blood` or `strings.blood` |
| an OWL RL rule | one line in `RULES` in `pkg/owlrl/rules.blood` (and the array's length); a case in `rule_cases()` in `pkg/owlrl/rules_tests.blood` |
| a rule over an RDF list | `pkg/owlrl/lists.blood` |
| an RDF syntax | a reader or writer in `pkg/rdf/io`; its name and extension in `pkg/pipeline/format.blood` |
| a `bonto` command or option | the `Cmd` enum in `apps/bonto/main.blood` (the help text is generated from it), then `run_command`; a test in `apps/bonto/bonto_tests.blood`; a row in `docs/cli.md` |
| a pipeline file key | `pkg/pipeline/config.blood`, including its `only_keys` list; `docs/pipelines.md` |
| an HTTP route | `answer` in `pkg/endpoint/endpoint.blood`, and the route list in `pkg/endpoint/app.blood`; `docs/http.md` |
| an MCP tool | `catalog()` and `call` in `pkg/kgmcp/tools.blood`; `docs/mcp.md` |

[docs/architecture.md](docs/architecture.md) explains how the packages fit together.

## Blood, for people who have not written it

A few things that surprise newcomers. The language guide has the full list under
`references/traps.md`.

- There are no imports. Every item lives in a namespace (`rdf.io.parse_turtle`), and a
  package names its dependencies in `package.blood`.
- Function names are global to a package, tests included: two test files cannot both define
  `priv fn load`.
- Parameters are borrowed by default. `mut` lets a function change its argument, `move`
  takes it. Passing a borrowed value into a struct literal needs `.clone()`.
- `str` has no `+`. Use interpolation: `"$dir: ${e.msg}"`.
- Slicing a `str` in the middle of a character traps. Index bytes with `s.byte(i)` and slice
  only at boundaries you have checked.
- A function lists what it needs from the host and how it can fail:
  `fn read(path: str) -> str needs { std.sys.Fs } fails { Failure }`. `?` passes a failure
  on; `try expr` turns it into a `Result`.
- Tests get a file system with `provide { std.sys.MemFs } { ... }`, so nothing touches the
  real disk.
- The linter is strict about copies and unused exports. Its messages say how to fix what it
  finds.

## Commits and pull requests

Commit subjects follow [Conventional Commits](https://www.conventionalcommits.org), scoped by
package:

```
feat(sparql): add the STRAFTER function
fix(rdf.io): report the column of an unterminated string
docs: describe the store directory
test(owlrl): cover prp-key with a three-member list
ci: cache the Blood packages
```

Use `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `ci` or `chore`. The body says what
changed and why, in full sentences. No session links.

A pull request says what it changes, how it was checked, and anything a reviewer should know
that the diff does not show. CI runs `blood check`, `blood lint`, `blood test` and the demo
pipeline on every push and pull request.

## License

The project is under the [Apache License 2.0](LICENSE). As its section 5 says, a contribution
you submit is under the same licence unless you state otherwise.
