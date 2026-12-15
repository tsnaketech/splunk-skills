# The internal indexes

## Contents

- [_internal](#_internal)
- [splunkd.log components](#splunkdlog-components)
- [metrics.log groups](#metricslog-groups)
- [_audit](#_audit)
- [_introspection](#_introspection)
- [REST endpoints](#rest-endpoints)
- [Reading log files directly](#reading-log-files-directly)

## _internal

The main diagnostic index. Key sourcetypes:

| Sourcetype | Source | Contains |
|---|---|---|
| `splunkd` | `splunkd.log` | Component messages, errors, warnings |
| `splunkd` | `metrics.log` | Periodic performance counters (30s intervals) |
| `scheduler` | `scheduler.log` | Scheduled search execution and skips |
| `splunkd_access` | `splunkd_access.log` | REST API calls |
| `splunk_web_access` | `web_access.log` | UI requests |
| `splunk_web_service` | `web_service.log` | UI backend |
| `splunkd_ui_access` | — | UI to splunkd calls |

First look at any platform:

```spl
index=_internal sourcetype=splunkd (ERROR OR WARN) log_level IN (ERROR, WARN) earliest=-24h@h
| stats count, latest(_time) AS last_seen BY host, component, log_level
| eval last_seen = strftime(last_seen, "%F %T")
| sort - count
```

The raw terms `(ERROR OR WARN)` are not redundant: `log_level` is a calculated field
in recent versions, so a filter on it alone reads every splunkd event (see
`splunk-spl/references/performance.md`, "Field filters that never reach the index").

Recurring components at the top of that list are where the problems are. A component
producing thousands of warnings a day is either broken or generating noise that masks
real problems — both worth resolving.

## splunkd.log components

Knowing which component owns which stage turns a vague symptom into a targeted search.

**Collection and input:**

| Component | Governs |
|---|---|
| `TailReader` | File monitoring — opening, reading, following |
| `WatchedFile` | Individual file state, rotation detection |
| `BatchReader` | Batch (one-shot) file inputs |
| `ExecProcessor` | Scripted inputs and modular inputs — **including UCC-built TAs** |
| `ModularInputs` | Modular input lifecycle |
| `HttpInputDataHandler` | HEC ingestion |
| `TcpInputProc` | Receiving from forwarders |

**Parsing pipeline, in order:**

| Component | Governs |
|---|---|
| `LineBreakingProcessor` | Event boundaries (`LINE_BREAKER`, `TRUNCATE`) |
| `AggregatorMiningProcessor` | Line merging (`SHOULD_LINEMERGE`) |
| `DateParserVerbose` | Timestamp extraction |
| `TypingProcessor` | `SEDCMD`, punct |
| `IndexProcessor` | Writing to buckets |

**Output and clustering:**

| Component | Governs |
|---|---|
| `TcpOutputProc` | Forwarding to indexers |
| `AutoLoadBalancedConnectionStrategy` | Forwarder load balancing |
| `CMMaster` / `CMPeer` | Cluster manager and peer coordination |
| `BucketReplicator` | Bucket replication |
| `SHCMaster` / `SHCSlave` | Search head cluster |

**Search:**

| Component | Governs |
|---|---|
| `SearchScheduler` | Scheduling decisions, concurrency |
| `SavedSplunker` | Saved search execution |
| `DispatchManager` | Search job dispatch |
| `SearchOperator:*` | Individual search commands |

`ExecProcessor` deserves special mention when working with add-ons: **anything a
modular input writes to stderr lands there**. For a UCC-built TA, a Python traceback in
the input script appears as an `ExecProcessor` message and nowhere else:

```spl
index=_internal sourcetype=splunkd component=ExecProcessor earliest=-24h
| search "*Traceback*" OR "*Error*" OR log_level=ERROR
| table _time, host, message
| sort - _time
```

That search is the fastest way to find out why a TA stopped collecting. See
`splunk-ucc-framework` for the TA's own logging, which is separate.

## metrics.log groups

`metrics.log` writes counters every 30 seconds. The groups worth knowing:

| Group | Reports |
|---|---|
| `queue` | Pipeline queue fill levels — **the key ingestion diagnostic** |
| `thruput` | Indexing throughput, per instance and per source |
| `tcpin_connections` | Inbound forwarder connections |
| `tcpout_connections` | Outbound connections to indexers |
| `per_index_thruput` | Volume per index |
| `per_sourcetype_thruput` | Volume per sourcetype |
| `per_host_thruput` | Volume per host |
| `pipeline` | Time spent per pipeline stage |
| `searchscheduler` | Scheduler state |
| `mpool` / `map` | Memory pools |

Queue fill is the single most informative ingestion metric:

```spl
index=_internal source=*metrics.log group=queue earliest=-4h
| eval fill_pct = round(current_size_kb / max_size_kb * 100, 0)
| timechart span=5m max(fill_pct) BY name
```

Volume attribution without touching licence data:

```spl
index=_internal source=*metrics.log group=per_sourcetype_thruput earliest=-24h@h
| stats sum(kb) AS kb BY series
| eval gb = round(kb/1024/1024, 2)
| sort - gb
| head 20
```

## _audit

Search activity and configuration changes. Retained longer than `_internal` on most
platforms, which makes it useful for "when did this change".

Search history:

```spl
index=_audit action=search info=completed earliest=-7d@d
| table _time, user, total_run_time, scan_count, event_count, search
| sort - total_run_time
```

Configuration changes — the search to run when something "just stopped working":

```spl
index=_audit action=edit_* OR action=delete_* earliest=-7d@d
| table _time, user, action, object, info
| sort - _time
```

Authentication:

```spl
index=_audit action=login attempt earliest=-24h@h
| stats count BY user, info, src
```

The `scan_count` versus `event_count` ratio in the first search identifies searches
doing far more work than they return — the usual culprits in a slow platform.

## _introspection

Resource usage, sampled per process. Retention is short (often 14 days), so it is for
current problems rather than history.

```spl
index=_introspection component=PerProcess earliest=-4h
| timechart span=5m avg(data.pct_cpu) AS cpu BY data.process_type
```

```spl
index=_introspection component=Hostwide earliest=-24h@h
| timechart span=10m avg(data.cpu_system_pct) AS sys, avg(data.cpu_user_pct) AS user BY host
```

Disk usage per partition:

```spl
index=_introspection component=DiskObjects earliest=-1h
| stats latest(data.available) AS available, latest(data.capacity) AS capacity BY data.mount_point, host
| eval pct_used = round((capacity-available)/capacity*100, 1)
| where pct_used > 80
```

KV store health, when search head cluster problems are suspected:

```spl
index=_introspection component=kvstore earliest=-1h
| table _time, host, data.*
```

## REST endpoints

Some state is only available live, not in an index:

```spl
| rest /services/server/info
| table splunk_server, version, server_roles, os_name, numberOfCores, physicalMemoryMB
```

```spl
| rest /services/server/health/splunkd/details
```

```spl
| rest /services/search/distributed/peers
| table title, status, disabled, version, replication_status
```

```spl
| rest /services/data/inputs/monitor
| table title, disabled, index, sourcetype, splunk_server
```

`| rest` runs against search peers and requires the relevant capability. It reflects
current state, which is exactly what is needed when the question is "what is configured
right now" rather than "what happened".

## Reading log files directly

When Splunk itself will not start, or `_internal` is not searchable:

```bash
tail -f $SPLUNK_HOME/var/log/splunk/splunkd.log
grep -i error $SPLUNK_HOME/var/log/splunk/splunkd.log | tail -50
tail -f $SPLUNK_HOME/var/log/splunk/metrics.log
tail -f $SPLUNK_HOME/var/log/splunk/scheduler.log
```

Startup problems specifically:

```bash
splunk btool check
splunk start --debug
```

Add-on logs live alongside, one file per input, named by the TA:

```bash
ls -la $SPLUNK_HOME/var/log/splunk/ta_*
```

A universal forwarder has no `_internal` searchable locally — its logs go to the
indexers if forwarding works, and only to disk if it does not. When a forwarder is
suspected, read `splunkd.log` on the host itself; the absence of data in `_internal` is
precisely the symptom being investigated.
