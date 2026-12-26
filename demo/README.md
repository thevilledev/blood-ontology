# The railway demo

A small knowledge graph that uses each family of OWL 2 RL features once, with questions
whose answers are checked on every run.

```sh
blood build bonto.main -o bonto
./bonto run demo/pipeline.toml
```

The run loads two sources into named graphs, applies one update, runs the rules, asks
fourteen questions, compares the consistency report, and writes two exports to `demo/out/`.
It ends with `15 of 15 checks passed` and exit status 0.

## What is here

| Path | Holds |
|---|---|
| `pipeline.toml` | the stages |
| `ontology.ttl` | classes, properties and restrictions, one feature family a block |
| `data.ttl` | places, stations, lines and operators, with one mistake left in on purpose |
| `updates/names-to-labels.ru` | moves a legacy `:name` to `rdfs:label` before reasoning |
| `rules/airport-link.rules` | one rule beyond OWL 2 RL, in the reasoner's rule syntax |
| `queries/*.rq` | the questions |
| `expected/*` | the answer each question must give, and the consistency report |

## What each question shows

| Question | Feature | Stated | Inferred |
|---|---|---|---|
| `lines.rq` | subclass, domain, range | no line is typed `:Line` | three lines |
| `neighbours.rq` | symmetric property | one neighbour of Pasila | two |
| `stations-per-city.rq` | range and subclass under `COUNT` | Vantaa has none | Vantaa has two |
| `finnish-places.rq` | transitive property, `owl:hasValue` | | ten places |
| `serves.rq` | property chain | | five line and city pairs |
| `operators.rq` | inverse, functional property, `owl:sameAs` | | two operator records share their labels |
| `same-operator.rq` | functional property | | `true` |
| `airport-lines.rq` | `owl:someValuesFrom` | | the ring rail |
| `commuter-stations.rq` | `owl:allValuesFrom` | | three stations |
| `airport-links.rq` | the custom rule | | two cities |
| `track.rq` | `CONSTRUCT` | | four triples |

The first three are asked twice, before and after the rules run, with a different expected
answer each time.

## The mistake

`data.ttl` says `:Stockholm :operates :ArlandaExpress`. Only an operator operates a line, and
nothing is both an operator and a place, so the data contradicts itself. The run reports it:

```
1 contradiction

cax-dw
  :Operator owl:disjointWith :Place .
  :Stockholm a :Operator .
  :Stockholm a :Place .
```

The pipeline expects exactly this report (`expected/consistency.txt`), so the run still
passes. Remove the line from `data.ttl` and the run fails until the report is updated.
To see where a triple came from:

```sh
./bonto explain -p demo/pipeline.toml -t ':Stockholm a :Operator'
```

```
:Stockholm a :Operator   [prp-dom]
  :operates rdfs:domain :Operator   [stated]
  :Stockholm :operates :ArlandaExpress   [stated]
```

## Changing it

After changing the ontology, the data or a query, run with `--bless` to rewrite the expected
answers, then read the diff before committing it: `--bless` records what the engine said,
not what is right.
