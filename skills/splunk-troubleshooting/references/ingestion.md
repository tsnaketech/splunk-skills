# Ingestion problems

Everything upstream of the index: collection, forwarding, queues, throughput.

## Contents

- [Is the data arriving at all](#is-the-data-arriving-at-all)
- [Reading blocked queues](#reading-blocked-queues)
- [The 256 KB/s throttle](#the-256-kbs-throttle)
- [Silent forwarders](#silent-forwarders)
- [File monitoring problems](#file-monitoring-problems)
- [Modular inputs and scripted inputs](#modular-inputs-and-scripted-inputs)
- [HEC](#hec)
- [Latency](#latency)

## Is the data arriving at all

Establish the fact before theorising:

```spl
index=<index> earliest=-24h@h
| stats count, max(_time) AS newest, max(_indextime) AS last_arrival BY sourcetype, host
| eval newest = strftime(newest, "%F %T"), last_arrival = strftime(last_arrival, "%F %T")
| sort last_arrival
```

If the source is entirely absent, widen to the whole platform — the data may be landing
somewhere unexpected:

```spl
| metadata type=hosts index=*
| eval last = strftime(lastTime, "%F %T"), recent = if(lastTime > relative_time(now(),"-1h"), "yes", "no")
| table host, totalCount, last, recent
| search host=*<partial_hostname>*
```

A frequent finding: the data is arriving, but into `main` or `lastChanceIndex` because
the target index does not exist on the indexers. Check for it:

```spl
index=main OR index=lastChanceIndex earliest=-24h@h
| stats count BY sourcetype, host
| sort - count
```

Index missing on the indexers is one of the most common ingestion faults, and it looks
exactly like "the data is not arriving" from the user's point of view. See
`splunk-ops/references/deployment.md` for why `indexes.conf` ends up on the wrong tier.

## Reading blocked queues

The Splunk ingestion pipeline is a chain of queues:

```
parsingQueue → aggQueue → typingQueue → indexQueue → [disk]
```

When one fills, everything upstream backs up. **The blockage is always downstream of
the first full queue** — so read the chain from the end.

```spl
index=_internal source=*metrics.log group=queue earliest=-4h
| eval fill_pct = round(current_size_kb / max_size_kb * 100, 0)
| timechart span=5m max(fill_pct) BY name
```

Interpretation:

| Pattern | Meaning |
|---|---|
| `indexQueue` full, others full behind it | Indexer cannot write fast enough — disk I/O, or too much volume |
| `typingQueue` full, `indexQueue` fine | `SEDCMD` or regex-heavy typing stage |
| `aggQueue` full | Line merging — usually `SHOULD_LINEMERGE=true` with a bad `BREAK_ONLY_BEFORE` |
| `parsingQueue` full only | Rare; usually the stage below just cleared |
| All queues empty but no data | Nothing is arriving — the problem is upstream, not here |

`indexQueue` blocked is the common one, and it usually means storage. Confirm before
recommending anything:

```spl
index=_introspection component=Hostwide earliest=-4h
| timechart span=5m avg(data.cpu_system_pct) AS sys_cpu BY host
```

```spl
index=_internal source=*metrics.log group=thruput name=index_thruput earliest=-4h
| timechart span=5m avg(instantaneous_kbps) AS kbps BY host
```

Raising queue sizes in `server.conf` does **not** fix a blocked `indexQueue` — it buys
a few more seconds of buffer against a sustained deficit. If the indexer cannot keep up,
the answer is more indexers, faster storage, or less data. Say this plainly rather than
suggesting a queue tune.

The `aggQueue` case is different and is genuinely fixable: it usually points at line
merging doing expensive work. Switching the sourcetype to `SHOULD_LINEMERGE = false`
with an explicit `LINE_BREAKER` typically resolves it — see `splunk-regex`.

## The 256 KB/s throttle

**Universal forwarders default to `maxKBps = 256`.** That is roughly 21 GB/day. A host
generating more than that silently falls permanently behind, and the lag grows without
bound.

This is one of the most common causes of "data is hours late" and it produces no error.

```ini
# limits.conf on the forwarder
[thruput]
maxKBps = 0        # unlimited; or a deliberate higher cap such as 2048
```

Detect it:

```spl
index=_internal source=*metrics.log group=thruput name=thruput host=<forwarder> earliest=-4h
| timechart span=5m avg(instantaneous_kbps) AS kbps
```

A line sitting flat at ~256 is the signature. It will look like a ceiling because it is
one.

Setting `maxKBps = 0` on every forwarder is not automatically right either — the
throttle exists to stop a forwarder saturating a shared link or the indexing tier.
Raise it deliberately on the hosts that need it.

## Silent forwarders

A dead forwarder generates nothing. Look for absence:

```spl
index=_internal source=*metrics.log group=tcpin_connections earliest=-7d
| stats latest(_time) AS last_seen, values(sourceIp) AS ip BY hostname
| eval hours_silent = round((now() - last_seen)/3600, 1)
| where hours_silent > 2
| sort - hours_silent
```

From the forwarder side, connection failures appear as:

```spl
index=_internal sourcetype=splunkd component=TcpOutputProc (WARN OR ERROR) log_level IN (WARN, ERROR) earliest=-24h
| stats count BY host, message
| sort - count
```

Common messages and their meaning:

- *Connection refused / cannot connect* — indexer down, firewall, or wrong port.
- *Applying quarantine* — the forwarder has removed an indexer from rotation after
  repeated failures; it will retry.
- *Failed to send data / socket error* — network instability, or the indexer's receiving
  queue is blocked.

Check the receiving side is actually listening:

```spl
| rest /services/data/inputs/tcp/cooked
| table title, disabled, splunk_server
```

## File monitoring problems

```spl
index=_internal sourcetype=splunkd component IN (TailReader, WatchedFile) (WARN OR ERROR) log_level IN (WARN, ERROR) earliest=-24h
| table _time, host, component, message
| sort - _time
```

Recurring causes:

- **Permissions** — the Splunk user cannot read the file. `TailReader` logs it once and
  moves on.
- **File rotation** — a file rotated in a way Splunk did not track, so it either
  re-reads from the start (duplicates) or misses the tail.
- **`crcSalt`** — files whose first 256 bytes are identical are treated as the same
  file. Common with log files that start with an identical header. `crcSalt = <SOURCE>`
  in `inputs.conf` disambiguates by path.
- **Fishbucket state** — Splunk records read positions in the fishbucket. If a file was
  read once, it is not re-read even after being emptied and refilled.

Checking what a monitor stanza is actually doing:

```bash
splunk btool inputs list --debug | grep -A10 "monitor:///var/log"
splunk cmd btool check
```

Resetting the read position for a specific file (use with care — it re-indexes and
duplicates):

```bash
splunk cmd btprobe -d $SPLUNK_HOME/var/lib/splunk/fishbucket/splunk_private_db \
    --file /var/log/myapp.log --reset
```

## Modular inputs and scripted inputs

For a TA-based input (including anything built with UCC), the failure usually shows in
`ExecProcessor` before it shows anywhere else:

```spl
index=_internal sourcetype=splunkd component=ExecProcessor earliest=-24h
| search "*Traceback*" OR log_level=ERROR
| table _time, host, message
| sort - _time
```

Then the TA's own log:

```spl
index=_internal source=*ta_<addon_name>*.log earliest=-24h
| table _time, log_level, message
| sort - _time
```

Confirm the input is enabled and scheduled:

```spl
| rest /services/data/inputs/all
| search title="*<input_name>*"
| table title, disabled, interval, index, splunk_server
```

Frequent causes for a TA that stopped collecting: expired credentials (the API returns
401 and the input logs it and exits), a checkpoint that advanced past valid data, a
proxy change, or a Python dependency broken by a Splunk upgrade. See
`splunk-ucc-framework` for the checkpoint and credential mechanics.

## HEC

```spl
index=_internal sourcetype=splunkd component=HttpInputDataHandler earliest=-24h
| stats count BY log_level, message
| sort - count
```

```spl
index=_internal sourcetype=splunkd_access uri_path="/services/collector*" earliest=-1h
| stats count BY status, uri_path
```

Status codes: 401 is a bad token, 403 a disabled token or a token without access to the
target index, 400 malformed JSON. A 200 with no data appearing means the token's index
does not exist or the event was dropped at parsing.

## Latency

Measured as `_indextime - _time`:

```spl
index=<index> earliest=-24h@h
| eval latency = _indextime - _time
| stats min(latency), avg(latency), p95(latency), max(latency) BY sourcetype
```

Interpreting the distribution matters more than the average:

- **Uniformly high** — throttling (`maxKBps`), a queue backlog, or a batch-collecting
  source.
- **High p95 with a normal average** — intermittent, often network or a periodic heavy
  job on the source.
- **Negative latency** — events dated in the future. A timestamp or timezone problem,
  not an ingestion one. Go to `data-quality.md`.
- **Growing steadily over time** — the pipeline is not keeping up at all; the deficit
  compounds. This one will not recover on its own.

Latency matters beyond tidiness: a scheduled detection filtering on `_time` misses
events that arrive after its window has passed. See `splunk-spl/references/detection.md`
for how to align the schedule with the measured latency.
