# Changelog

## Unreleased

- HTTP writes roll back when reasoning fails. A stale writer returns 409. Other save
  failures return 503. Restart and verify the store before retrying.
- HTTP and MCP cap logical work and inference by default. Large responses may now
  be refused. See the [CLI options](docs/cli.md#serve) before upgrading.
- The HTTP server checks local Host headers, rejects browser writes, caps connections
  and logs timings and save outcomes on stderr. A Linux read-only supervisor adds
  a deadline and memory cap.
- The Linux x86-64 candidate includes Blood notices and a checksum. It reads and
  writes bonto-store-1. Back up the store and previous binary before upgrading.
