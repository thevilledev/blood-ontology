# The MCP server

`bonto mcp` speaks the [Model Context Protocol](https://modelcontextprotocol.io) on standard
input and output, so an AI assistant can explore a graph. Every tool only reads.

## Connecting a client

A client starts it as a command. For clients configured with JSON:

```json
{
  "mcpServers": {
    "railway": {
      "command": "/path/to/bonto",
      "args": ["mcp", "-p", "/path/to/demo/pipeline.toml"]
    }
  }
}
```

Use absolute paths: the client decides the working directory. Any way of naming a graph
works in `args`: files, `-p PIPELINE.toml` or `--store DIR`.

## Tools

| Tool | Arguments | Answers |
|---|---|---|
| `schema_summary` | `limit` (1 to 500, default 40) | statement counts, graphs, prefixes ready to paste into a query, classes and properties by use (in all, and stated), and the consistency report |
| `sparql_query` | `query`, `format` | a SELECT, ASK, CONSTRUCT or DESCRIBE query, as `tsv` (default for tables), `csv`, `json`, `xml`, `ttl` (default for graphs) or `nt` |
| `describe` | `iri` | what the graph says about one resource, as Turtle, and which properties point at it |
| `explain_inference` | `triple` | the rules and stated triples behind an inferred triple |

`iri` takes `<http://...>`, a bare IRI or a prefixed name. `triple` is written the Turtle
way: `:Stockholm a :Operator`.

A good first call is `schema_summary`: its prefix lines and class and property names are
what the other tools need.

## Behaviour worth knowing

- **Read-only.** An update sent to `sparql_query` is a syntax error, and the server opens no
  files and no connections after it has loaded the graph.
- **Reasoning.** `--reason` runs the rules first; a pipeline that reasons, or a store that
  holds inferred triples, already has them. Without any of these nothing is inferred and
  `explain_inference` says so.
- **Limits.** `--max-rows N` (default 100000) bounds a query's work. An answer over
  `--max-bytes` (default 256 KiB) is refused with a hint to ask for less, never cut short.
- **The summary leaves the built-in vocabularies out.** Terms of RDF, RDFS, OWL and XSD are
  not counted as subjects: the rules infer many facts about them that say nothing about the
  data.
- **Standard output carries only the protocol.** Problems loading the graph go to standard
  error and the command exits before the conversation starts.

## Trying it by hand

Each line of input is one JSON-RPC message:

```sh
printf '%s\n' \
  '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"me","version":"0"}}}' \
  '{"jsonrpc":"2.0","method":"notifications/initialized"}' \
  '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"schema_summary","arguments":{}}}' \
  | bonto mcp -p demo/pipeline.toml
```

## In Blood code

`kgmcp.call(kg, limits, name, arguments)` answers one tool call and never fails; the tests
call it directly. See [`pkg/kgmcp`](../pkg/kgmcp).

Each SPARQL evaluation also has a `--max-work` budget. Startup reasoning respects
`--max-inferred` and tighter pipeline limits. See [defaults](cli.md#mcp).
