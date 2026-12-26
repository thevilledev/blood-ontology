# Pipeline files

A pipeline is a TOML file that says how to build a knowledge graph and what it must answer.
`bonto run FILE.toml` runs it; any other command takes `-p FILE.toml` to work on the graph
it builds.

A run goes through these stages in order:

1. **load** each source into its graph
2. **update**: apply the SPARQL updates
3. **check** the questions marked `stated`
4. **reason**: run the rules, compare the consistency report
5. **check** the other questions
6. **export**

Paths are relative to the pipeline file and may not leave its directory. A key the reader
does not know is an error, not a setting silently ignored.

## The file

```toml
name = "railway demo"
base = "http://example.org/rail/"  # optional: base IRI of sources and queries
now = "2026-01-01T00:00:00Z"       # optional: what NOW() answers, so a run can be repeated

[[source]]                         # one or more, loaded in order
path = "ontology.ttl"
graph = "http://example.org/rail/ontology"   # optional: the default graph when left out
format = "ttl"                     # optional: when the extension does not say

[[update]]                         # optional: SPARQL updates applied after loading
path = "updates/names-to-labels.ru"

[reason]                           # optional: the rules run unless profile = "none"
profile = "owlrl"
rules = ["rules/airport-link.rules"]         # files of extra rules, one rule a line
max_inferred = 100000              # give up past this many inferred triples
report = "expected/consistency.txt"          # the consistency report the data must give

[[check]]                          # a competency question
name = "cities each line serves"
query = "queries/serves.rq"
expect = "expected/serves.tsv"     # compared byte for byte; the extension picks the format
stated = true                      # optional: ask before the rules run

[[export]]
path = "out/railway.nq"            # the extension picks the syntax, or say format = "nq"
part = "all"                       # all, stated, inferred or default; or graph = "<iri>"
```

## Keys

| Table | Key | Meaning |
|---|---|---|
| top level | `name` | shown in the run's output |
| | `base` | base IRI for relative IRIs; default: each file's own `file:` IRI |
| | `now` | the time `NOW()` answers; default `1970-01-01T00:00:00Z` |
| `[[source]]` | `path` | an RDF file |
| | `graph` | the named graph for the file's default-graph statements |
| | `format` | `nt`, `nq`, `ttl`, `trig` or `rdf`, when the extension does not say |
| `[[update]]` | `path` | a file holding a SPARQL update request |
| `[reason]` | `profile` | `owlrl` (default) or `none` |
| | `rules` | files of [extra rules](reasoner.md#writing-your-own-rules) |
| | `max_inferred` | a limit on inferred triples; 0 or absent for none |
| | `report` | the file holding the expected consistency report |
| `[[check]]` | `name` | shown in the run's output |
| | `query` | a file holding a SPARQL query |
| | `expect` | the expected answer: `.tsv`, `.csv`, `.json`, `.xml` for a table, `.nt` or `.ttl` for a graph |
| | `stated` | `true` to ask before the rules run |
| `[[export]]` | `path` | the file to write |
| | `format` | the RDF syntax, when the extension does not say |
| | `part` | `all`, `stated`, `inferred` or `default` |
| | `graph` | one named graph, in place of `part` |

## Checks

An expected answer is compared byte for byte, so the order of rows matters: give every
checked query an `ORDER BY`.

Without a `report`, any contradiction fails the run. With one, the run passes only when the
data gives exactly that report. Data that is meant to hold a mistake can therefore be tested
like anything else.

`bonto run --bless` writes each expected answer that is missing or different. It records
what the engine said, not what is right: read the diff before committing it.

## What a run prints

```console
$ bonto run demo/pipeline.toml
pipeline  railway demo
loaded    ontology.ttl: 57 statements
loaded    data.ttl: 40 statements
updated   1 update file applied
stated    97 statements
inferred  239 triples in 5 rounds
contradictions 1
  ok      lines, as stated
  ...
  ok      track between neighbours
exported  out/railway.nq
exported  out/inferred.ttl
15 of 15 checks passed
```

A failed check shows the first line that differs, and the exit status is 1.
[`demo/`](../demo/README.md) walks through the complete example.
