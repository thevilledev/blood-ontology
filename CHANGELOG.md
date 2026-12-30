# Changelog

## Unreleased

## [v0.2.0](https://github.com/thevilledev/blood-ontology/releases/tag/v0.2.0) — 2026-12-30

- HTTP writes roll back when reasoning fails. A stale writer returns 409. Other save
  failures return 503. Restart and verify the store before retrying.
- HTTP and MCP cap logical work and inference by default. Large responses may now
  be refused. See the [CLI options](docs/cli.md#serve) before upgrading.
- The HTTP server checks local Host headers, rejects browser writes, caps connections
  and logs timings and save outcomes on stderr. A Linux read-only supervisor adds
  a deadline and memory cap.
- The Linux x86-64 candidate includes Blood notices and a checksum. Blood 0.0.28
  rejects v3 SSTables from Blood 0.0.23. Keep the previous binary and an offline
  backup and [export into a fresh store](docs/store.md#upgrading-from-blood-0023).
