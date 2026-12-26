# Run a read-only local endpoint with systemd

Use a dedicated Ubuntu 24.04 x86-64 host with trusted local users, Python 3, curl
and systemd. Every local process can query the graph. The listener binds to
127.0.0.1:3030. Keep port 3030 free and keep external clients off this host.
HTTP writes are disabled. The storage engine opens database files for recovery,
so give the service a writable copy of a stopped store. Keep the source and
[offline backup](store.md#offline-backup-restore-and-rollback) outside its reach.

## First installation

Verify the [Linux candidate](release.md) and run these commands from the extracted
directory. Set STORE to the absolute path of a stopped, verified store. Use fresh
destinations. The service account owns only the working store.

```sh
STORE=/absolute/path/to/stopped-store
sudo useradd --system --user-group --home-dir /var/lib/bonto --no-create-home --shell /usr/sbin/nologin bonto
sudo install -d -m 0755 /opt/bonto /opt/bonto/scripts
sudo install -m 0755 bonto /opt/bonto/bonto
sudo install -m 0644 VERSION /opt/bonto/VERSION
sudo install -m 0644 scripts/serve_readonly.py /opt/bonto/scripts/
sudo install -d -o root -g bonto -m 0750 /var/lib/bonto
sudo cp -a "$STORE" /var/lib/bonto/kg
sudo chown -R bonto:bonto /var/lib/bonto/kg
sudo chmod -R u+rwX,go-rwx /var/lib/bonto/kg
sudo install -m 0644 deploy/bonto.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now bonto.service
```

The unit waits up to 75 seconds for startup, including a local readiness probe.
Verify a known answer from your dataset after every install or restore. For the
demo store this query should return true.

```sh
curl -fsS --noproxy '*' -H 'Content-Type: application/sparql-query' -H 'Accept: text/csv' \
  --data 'ASK { ?s ?p ?o }' http://127.0.0.1:3030/sparql
sudo journalctl -u bonto.service -n 30 --no-pager
```

## Operation and recovery

- Monitor GET / for HTTP 200 and use a known ASK result to detect a stale or
  incorrect dataset. Alert on failed readiness, repeated watchdog timeouts,
  memory kills and a failed unit. Inspect service memory and restarts with
  `systemctl show bonto -p MemoryCurrent -p NRestarts -p Result`.
- The [supervisor](http.md#supervised-read-only-store-on-linux) replaces a worker
  after 10 seconds of evaluation. All clients disconnect during reload. The worker
  has 4096 MiB of address space and the entire unit has a 4 GiB memory ceiling.
  Measure the [actual workload](capacity.md) before adjusting limits. Use
  `sudo systemctl edit bonto` for overrides. Clear ExecStart before replacing it.
- systemd retries failed starts or abnormal exits after five seconds. Three starts
  in five minutes exhaust the allowance. Inspect the journal, correct the cause,
  then run `sudo systemctl reset-failed bonto` and `sudo systemctl start bonto`.
- For upgrades or dataset refreshes, drain clients and stop the unit. Move the old
  installation and working store aside, retain the corresponding unit and repeat
  the installation with fresh directories and the existing account. Restart and
  verify known answers. If checks fail, stop the service, restore the previous
  binary, supervisor, unit and matching store together, reload systemd and start
  again. Never replace a running worker's store in place.
