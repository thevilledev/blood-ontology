# Known limits

What is not supported, and where behaviour differs from the specifications. For the
reasoner's departures from the OWL 2 RL rule tables, see
[reasoner.md](reasoner.md#where-it-departs-from-the-rule-tables).

## Scale

- **General SPARQL and updates require the graph in memory.** Simple `query --indexed` and [indexed subject
  lookups](store.md#indexed-reads) can read selected quads directly from disk.
  [Bulk import](store.md#bulk-import) streams one N-Triples or N-Quads file into a new store.
  See [capacity measurements](capacity.md) for load, query, update and recovery costs.
- **Full comparison for some writes.** Durable HTTP edits without reasoning
  and CLI updates write net quad changes. Ordinary `load`, HTTP reasoning and changes
  outside the edit log require a whole-graph comparison. A term stays on disk after its last statement is removed
  ([compacting a store](store.md#what-is-inside)).

## SPARQL

- **`SERVICE` is parsed but not evaluated.** `SERVICE SILENT` contributes nothing and plain
  `SERVICE` is an error.
- **`LOAD` fetches nothing.** The engine opens no files and no connections itself; it reads
  only documents its caller hands it. `bonto` and pipelines hand it local files named by
  `file:` IRI. The HTTP endpoint and the MCP server hand it none.
- **`xsd:integer` and `xsd:decimal` values are 96-bit decimals**, about 28 digits. Arithmetic
  past that is an expression error, not a wrong answer.
- **`REGEX` and `REPLACE` use the syntax of Blood's `regex` package**, which is close to but
  not the same as XPath's. The flags `i`, `s`, `m`, `x` and `q` are supported.
- **Nesting is capped at 256.** A query may nest 256 levels deep, counting chained
  operators, and its plan may be 256 operators deep. Longer ones are refused with an error
  rather than risk the stack.
- **Empty named graphs survive store restarts.** SPARQL Update and Graph Store
  writes can register them. File import and export operate on statements, so a
  round trip through RDF files loses empty names, including with TriG.
- **`DESCRIBE` gives the concise bounded description** of each resource: its own statements,
  following blank nodes.
- **`NOW()` and `RAND()` come from the caller.** A pipeline fixes the time so that a run can
  be repeated; `bonto query` reads the clock.

## RDF syntaxes

- **RDF/XML is read, not written.**
- **The Turtle writer does not fold** collections into `( )` or blank nodes into `[ ]`.
- **RDF 1.1 only.** No RDF 1.2 triple terms, no JSON-LD.

## The HTTP endpoint

- **Per-request budgets.** HTTP and MCP enforce row and work limits. The work
  budget counts operator rows, scan probes and matches, join candidates, path steps,
  sort and grouping inputs, template evaluations and update operations and changes.
  An update shares the budget across operations. The counters measure logical work.
  Parsing, individual expressions, sorting comparisons and reasoning can still take
  substantial time. Inference has its own statement cap. Response limits check tables
  between rows and graphs between statements, so a single large value, the result
  dataset and intermediate tables can still consume significant RAM. MCP summaries and
  explanations are checked after construction. See [CLI defaults](cli.md#serve).
- **No authentication and no TLS**, which is why it binds to this machine only.
- **`using-graph-uri` and `using-named-graph-uri` are refused**: write `USING` in the update.

## Not built

SHACL, JSON-LD, federation, incremental retraction of inferences (a change runs the rules
again from the stated triples), and query access for more than one process at a time.

## Deployment limits

For a wall-clock deadline and address-space cap on a read-only Linux store, use the
[supervisor](http.md#supervised-read-only-store-on-linux). Concurrent reads have individual deadlines.
Recovery closes every
connection and reloads the dataset. Size the deadline and memory cap for the workload.
Direct HTTP requires a trusted local machine. It defaults to serial execution.
With [multiple workers](http.md#concurrent-reads), SPARQL readers share a committed
snapshot. Small journaled edits can reuse an idle snapshot. Publishing while a
reader holds the snapshot still copies the graph. Graph Store requests and writes
still use a single writer. MCP processes one request at a time.
