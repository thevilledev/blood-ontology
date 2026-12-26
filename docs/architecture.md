# Architecture

One package per layer. Each depends only on the ones below it.

```
                         apps/bonto          the command line
                             |
          +------------------+------------------+
          |                  |                  |
      endpoint             kgmcp             persist
     HTTP protocol        MCP tools       store directory
          |                  |                  |
          +--------+---------+                  |
                   |                            |
               pipeline     knowledge graph, pipeline files
               /       \                        |
           sparql      owlrl                    |
     query and update   reasoner                |
               \       /                        |
               rdf.store    indexed quads  -----+
                   |
              rdf, rdf.io   terms, dictionary, datasets; parsers and writers
                   |
                  iri       parsing, reference resolution
```

`endpoint` also uses `persist`, to save each change. `sparql` uses `owlrl` only in its
entailment tests.

## Who may touch the host

Every package declares its capabilities. The libraries have none, so they cannot read a
file, open a socket or read the clock: what they need is passed in.

| Package | Capabilities | Blood packages used |
|---|---|---|
| `iri`, `rdf`, `rdf.store`, `owlrl` | none | |
| `rdf.io` | none | `xml` (tokens for RDF/XML) |
| `sparql` | none | `regex`, `decimal`, `xml` |
| `pipeline` | files | `toml` |
| `persist` | files | `kv` |
| `kgmcp` | files | `mcp` |
| `endpoint` | files, network, clock, and the rest `http` needs | `http`, `kv` |
| `bonto` | all of the above, standard input and output | `http`, `kv`, `mcp`, `mcp.stdio` |

Some test files also use Blood's `verify` package for randomized checks.

This is why `NOW()` comes from `sparql.Options` and `LOAD` from a list of documents: the
query engine cannot get either for itself.

## How data moves

**Terms are interned.** `rdf.Dictionary` gives every distinct term one `TermId`, a `u32`.
Everything above it works on ids: a quad is four of them, and comparing terms is comparing
integers. Id 0 is the default graph.

**The store keeps four sorted indexes** (SPOG, POSG, OSPG, GSPO), so any pattern with a
bound position is a range scan. It also counts statements per predicate and per graph, which
the query planner uses to order joins.

**A query goes through five steps**, one file each in `pkg/sparql`:

| Step | File | Does |
|---|---|---|
| tokens | `lex.blood` | the parser never looks at the query text itself |
| syntax | `parse.blood`, `parse_expr.blood` | recursive descent to an AST (`ast.blood`) |
| scope | `check.blood` | the variable rules the grammar does not state |
| algebra | `translate.blood` | section 18.2 of the SPARQL 1.1 Query spec, into an arena of operators (`algebra.blood`) |
| evaluation | `eval.blood`, `tables.blood`, `path.blood`, `expr.blood` | each operator turns tables of ids into a table of ids |

A value an expression computes gets an id in a dictionary local to that query
(`terms.blood`), so a query never writes to the store.

**An update is journalled.** Every change of a request goes through a journal, and a failing
operation rolls the whole request back.

**The reasoner matches only new triples.** Each round joins the triples added in the round
before against the rest. Rules are data: patterns over ids, parsed from the text in
`rules.blood`.

**Protocols are plain functions.** `endpoint.answer(mut server, ask) -> Reply` and
`kgmcp.call(kg, limits, name, arguments)` take values and return values, and never fail.
The HTTP and MCP machinery is a thin layer around each, so tests call them directly.

## Untrusted input

Parsers return a typed failure with a line and a column and never trap. Recursion is capped,
so deeply nested input is refused instead of exhausting the stack. Each parser has a fuzz
test that feeds it arbitrary bytes.

A name that arrives from outside an RDF parser, such as a URL parameter, a config key or a
tool argument, is checked with `iri.is_writable` before it becomes a term.
`iri.is_absolute` only looks for a scheme.

## Using the packages from Blood code

`pipeline.Kg` is the easiest way in: a store, its prefixes and the last reasoning report,
with one method per stage.

```blood
let kg = pipeline.Kg.new()
let data = "@prefix : <http://example.org/> .\n@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n:Dog rdfs:subClassOf :Animal .\n:rex a :Dog .\n"
let added = kg.load_text(data, .Turtle, "http://example.org/", "", "pets.ttl")?   // 2

kg.reason(pipeline.Reasoning { explain: true })?

let answer = kg.query("SELECT ?x WHERE { ?x a <http://example.org/Animal> }", "question", "", sparql.Options { union_default: true })?
let text = pipeline.render(answer, .Tsv, kg.prefixes)?        // "?x\n<http://example.org/rex>\n"

let triple = kg.find_triple(":rex a :Animal", "")?
let why = kg.explain(triple)?                                 // the tree `bonto explain` prints
```

This example is a test in `pkg/pipeline/pipeline_tests.blood`, so it runs as written.

One level down, without `pipeline`:

| To | Call |
|---|---|
| parse RDF | `rdf.io.parse_turtle(text, base, mut dataset)`, likewise `parse_trig` and `parse_rdfxml`; `parse_ntriples(text, mut dataset)` and `parse_nquads` take no base |
| hold it | `rdf.store.Store.new()`, `store.add_dataset(dataset)`, `store.matching(Pattern { p: .Some(id) })` |
| query | `sparql.query(store, text, base, options)` gives `sparql.Results`: `.Solutions`, `.Boolean` or `.Graph` |
| update | `sparql.update(mut store, text, base, options, documents)` |
| reason | `owlrl.materialize(mut store, options)` gives an `owlrl.Report` |
| keep on disk | `persist.open(dir, create, mut store, mut prefixes)`, then `synced.save(store, prefixes)` |

To depend on a package from another package of this workspace, name it in `package.blood`:
`Dep { name: "pipeline" }`.
