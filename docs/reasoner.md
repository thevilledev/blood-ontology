# The reasoner

The reasoner runs the OWL 2 RL/RDF rules
([OWL 2 Profiles, section 4.3](https://www.w3.org/TR/owl2-profiles/#Reasoning_in_OWL_2_RL_and_RDF_Graphs_using_Rules))
forward over a graph until nothing new follows.

```sh
bonto reason data.ttl                     # write what follows, as Turtle
bonto query data.ttl --reason -e '...'    # let inferred triples answer a query
bonto explain data.ttl -t ':rex a :Animal'
```

## What it does

- **Inferred triples go to a graph of their own**, `urn:blood-ontology:inferred`. The stated
  data is never changed, so dropping that one graph undoes a run.
- **Contradictions are reported, not raised.** A rule whose conclusion is `false` adds
  nothing; its match is listed in the consistency report with the triples that make it.
  `bonto reason --strict` and a pipeline without an expected report turn one into a failure.
- **Every inferred triple can be explained**: the rule that first gave it, and the triples
  that rule matched, down to stated ones.
- **Only new triples are matched each round.** A slow mode that rematches everything gives
  the same closure, and a test checks that it does.

The output also holds facts about the built-in vocabularies, such as
`owl:Thing a owl:Class`. The rule tables state them outright.

## The consistency report

```console
$ bonto reason demo/ontology.ttl demo/data.ttl > /dev/null
1 contradiction

cax-dw
  :Operator owl:disjointWith :Place .
  :Stockholm a :Operator .
  :Stockholm a :Place .
```

Each entry names the rule and shows the triples that matched it. The report is on standard
error; consistent data prints nothing.

## Explanations

```console
$ bonto explain -p demo/pipeline.toml -t ':Stockholm a :Operator'
:Stockholm a :Operator   [prp-dom]
  :operates rdfs:domain :Operator   [stated]
  :Stockholm :operates :ArlandaExpress   [stated]
```

Each line is a triple with, in brackets, the rule that gave it or `stated`. Under an
inferred triple are the triples its rule used, indented. Rule names are those of the OWL 2
RL tables, so `prp-dom` can be looked up there.

## Writing your own rules

A rule file holds one rule a line. Blank lines and lines starting `#` are skipped.

```
# name: body -> head
grandparent: ?a <http://example.org/parent> ?b . ?b <http://example.org/parent> ?c -> ?a <http://example.org/grandparent> ?c

# A head of `false` reports a contradiction.
no-self-parent: ?a <http://example.org/parent> ?a -> false
```

| Part | Written |
|---|---|
| name | a word and a colon at the start of the line; it is what explanations and reports show |
| pattern | subject, predicate, object, separated by spaces |
| body, head | patterns separated by ` . ` |
| variable | `?name`; a variable in the head must be bound by the body |
| term | a full IRI in angle brackets, or a name with one of the prefixes `rdf:`, `rdfs:`, `owl:`, `xsd:` |
| contradiction | a head of `false` |
| condition | `where ?n = 1` at the end: the variable is a literal with that whole-number value |

Run them alongside the built-in rules with `bonto reason --rules FILE` (repeatable), or name
the file in a pipeline's `[reason] rules`. Other commands take custom rules through a
pipeline: `bonto explain -p pipeline.toml ...`.

A rule cannot make new terms: its head uses only the terms it names and the variables its
body binds. So a run always ends, though a careless rule can infer a great many triples;
`--max-inferred N` and `max_inferred` stop a run that goes past N.

## Where it departs from the rule tables

- **eq-ref is not applied to every term.** `x owl:sameAs x` is inferred only for an `x` that
  is the same as some other term.
- **A triple RDF cannot state is not inferred**: one with a literal as subject, or with a
  predicate that is not an IRI. So dt-type2, dt-eq and dt-diff add no triples. Two literals a
  rule makes equal are compared by value instead, and different values are a contradiction.
- **Lists are read from stated triples only**, in the rules over `owl:intersectionOf`,
  `owl:propertyChainAxiom`, `owl:hasKey` and the rest. cls-int1, prp-spo2 and prp-key take
  lists of at most 28 members; longer ones are named in the report, not silently dropped.
- **Datatypes**: literals are checked against the OWL 2 RL datatypes except `rdf:XMLLiteral`
  and `rdf:PlainLiteral`.

## Conformance

With the reasoner, 43 of the 70 W3C SPARQL 1.1 entailment cases are answered. The other 27
need OWL 2 DL, RIF rule sets, RDFS entailment outside OWL 2 RL, or a class expression in the
query; see the [conformance table](../README.md#conformance).

## In Blood code

```blood
let report = owlrl.materialize(mut store, owlrl.Options { explain: true })?
if !report.consistent() { ... }
```

`owlrl.Options` also takes extra `rules`, a `max_inferred` limit, `only` a named subset of
rules, and `axioms: false` to leave out the triples the tables state outright.
`owlrl.forget` drops the inferred graph. The plain rules are the `RULES` table in
[`pkg/owlrl/rules.blood`](../pkg/owlrl/rules.blood), in the syntax above; the rules over lists
are built in [`pkg/owlrl/lists.blood`](../pkg/owlrl/lists.blood).
