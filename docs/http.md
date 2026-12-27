# The HTTP endpoint

```sh
bonto serve -p demo/pipeline.toml          # read-only, http://127.0.0.1:3030/sparql
bonto serve data.ttl --allow-update --reason --port 8080
```

`bonto serve` listens on `127.0.0.1` only and holds the graph in memory. Nothing is written
back to the files it was loaded from; use a [store directory](store.md) to keep changes.

## Routes

| Request | Does |
|---|---|
| `GET /sparql?query=...` | answers a query ([SPARQL 1.1 Protocol](https://www.w3.org/TR/sparql11-protocol/)) |
| `POST /sparql` with a form, or an `application/sparql-query` body | the same |
| `GET /sparql` without a query | describes the service in Turtle |
| `POST /update` with a form, or an `application/sparql-update` body | applies an update |
| `GET /data?default`, `GET /data?graph=IRI` | reads one graph ([Graph Store Protocol](https://www.w3.org/TR/sparql11-http-rdf-update/)) |
| `PUT /data?...` | replaces one graph with the body |
| `POST /data?...` | adds the body to one graph |
| `DELETE /data?...` | deletes one graph |

An empty Turtle PUT creates or empties a named graph. POST with an empty
Turtle body creates a missing graph and preserves existing statements.
GET returns 200 for an empty graph. DELETE removes the name and subsequent
GET returns 404. See [store upgrades](store.md#what-is-inside).

## Examples

```sh
# A query, answered as CSV
curl -G http://127.0.0.1:3030/sparql -H 'Accept: text/csv' \
     --data-urlencode 'query=SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }'

# An update (the server needs --allow-update)
curl http://127.0.0.1:3030/update -H 'Content-Type: application/sparql-update' \
     --data-binary 'INSERT DATA { <http://example.org/a> a <http://example.org/B> }'

# Replace one named graph with a Turtle file
curl -X PUT 'http://127.0.0.1:3030/data?graph=http://example.org/g' \
     -H 'Content-Type: text/turtle' --data-binary @more.ttl
```

## Content types

| Answer | `Accept` | Default |
|---|---|---|
| a table or a truth value | `application/sparql-results+json`, `application/sparql-results+xml`, `text/csv`, `text/tab-separated-values` | JSON |
| a graph | `text/turtle`, `application/n-triples` | Turtle |

The `Accept` header chooses, with `q` values honoured. A graph is sent to the server as
`text/turtle`, `application/n-triples` or `application/rdf+xml`.

## Status codes

| Status | Means |
|---|---|
| 200 | answered |
| 201, 204 | a graph was made; a change was applied |
| 400 | a malformed request or query, with `line:column: reason` as the body |
| 403 | the server is read-only |
| 404 | no such graph, or no such path |
| 405, 406, 415 | a wrong method, `Accept` or `Content-Type` |
| 413 | the body is larger than `--max-body` |
| 409 | another writer changed the store, restart to reload it |
| 500 | query row limit or rejected change, including a reasoning failure |
| 503 | store unavailable, restart and verify the saved state before retrying |

## Behaviour worth knowing

- **The dataset.** `default-graph-uri` and `named-graph-uri` parameters replace the query's
  own `FROM`. Without either, a query sees every graph.
- **Updates.** A reasoning failure restores the previous graph and its inferences.
  Allow memory for a second graph during writes with reasoning or persistence.
  A storage failure suspends service until restart ([recovery](store.md#what-to-avoid)). `LOAD` fetches nothing. The protocol's
  `using-graph-uri` parameters are refused: write `USING` in the update.
- **Reasoning.** With `--reason`, over a pipeline that reasons, or over a store that holds
  inferred triples, the rules run again after every change, the pipeline's own rule files
  included. The graph of inferred triples cannot be written by hand.
- **Limits.** `--max-rows N` refuses a query once its work passes N rows, counting
  intermediate rows, not only the answer. The [work limit](limits.md#the-http-endpoint) also bounds
  scans and joins. See `--max-work`, `--max-inferred` and `--max-bytes` in
  [serve options](cli.md#serve). A limit refusal returns 500 before sending results.
- **Local clients only.** There is no authentication and no TLS, which is why the server
  binds to this machine only. Put a reverse proxy in front of it before exposing it.

## In Blood code

The protocol is a plain function, `endpoint.answer(mut server, ask) -> Reply`, with no HTTP
machinery in it; the tests call it directly. `endpoint.Sparql` is the `http.App` layer around
it. See [`pkg/endpoint`](../pkg/endpoint).

## Running locally

Use Host `127.0.0.1:PORT` or `localhost:PORT`. The CLI rejects writes with Origin or
Sec-Fetch-Site headers. Use a trusted local client. Any process on the machine can
send requests. The listener accepts up to 32 connections, with a 10 second read
progress timeout and a 15 second idle timeout.

Check readiness with GET / and expect 200. Watch stderr for paired `bonto.begin` and
`bonto.end` records around evaluation. In serial mode these include status, outcome, milliseconds
waiting for the graph lock, elapsed milliseconds and the writer's last acknowledged
generation (0 without a writer). These records omit request bodies, graph names and
query text. Transport rejections before evaluation can occur without these records.
Drain clients before stopping the process. After an interrupted write follow
[store recovery](store.md#what-to-avoid).

### Concurrent reads

Run `bonto serve --store DIR --workers 4` to admit up to four requests at once.
Add `--allow-update` for one writer. The default of one worker uses the serial
handler. The runtime may impose a lower ceiling than 32 workers.

Each `/sparql` query pins one committed snapshot. A query admitted during a
write can finish on the previous generation. The writer publishes the next
generation after a successful save and before replying. A storage failure
suspends new queries until restart. Graph Store operations and GET / share
the writer lock. A busy lock, full pool or request older than one second
at worker entry yields 503. The age check runs before evaluation. The HTTP
worker transport also caps each serialized reply at 16 MiB, including headers.

When no query holds the snapshot, the writer can apply a committed journal
directly to it under the publication lock. This requires at most 1,024 changes
in each category (quads, empty graph names and new dictionary terms). Pinned
snapshots, larger edits and writes without a journal (including reasoning)
require a fresh copy built outside that lock.

Allow memory for the writer, the initial reader copy, a replacement copy,
older generations still pinned by active queries and each worker's
intermediate results. Use serial mode for tight memory budgets. Worker logs
pair begin and end records by request ID and include the generation on
SPARQL reads, status, request age at entry and elapsed milliseconds.

Run `python3 -B scripts/readers.py --seconds 1800` from the repository root
on Linux for the eight-reader, one-writer consistency and restart test.

### Supervised read-only store on Linux

Run with Python 3 and the matching binary from the same release.

```sh
python3 scripts/serve_readonly.py --bonto ./bonto --store kg --seconds 10 --memory-mib 4096
```

The supervisor limits virtual address space for the whole process. Pass
`--workers 4` to allow four concurrent requests within that budget. The
default is one. A separate monotonic deadline starts for each evaluation
when the supervisor reads its begin marker. Completing a fast request leaves
other requests' deadlines running. Any timeout closes all connections and reloads the
store in a fresh worker. Wait for readiness before retrying. A startup failure or
worker crash exits the supervisor for investigation. Keep stderr draining to a log.
Stop the supervisor with SIGTERM. The worker always opens an existing store read-only.
Direct `bonto serve`, writes and MCP use logical budgets without a wall-clock deadline.
