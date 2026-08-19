---
name: splunk-troubleshooting
description: Diagnose a broken or degraded Splunk platform using the internal indexes — missing or late data, blocked indexing queues, silent forwarders, skipped or slow scheduled searches, wrong timestamps, misassigned sourcetypes, cluster bucket problems. Use this skill whenever the user reports that something in Splunk stopped working, data is missing or delayed, a search returns nothing it used to return, alerts stopped firing, ingestion is lagging, or the platform is slow. Also use for French phrasings ("les données n'arrivent plus", "pourquoi ma recherche ne remonte rien", "Splunk est lent", "mes alertes ne partent plus"). Do NOT use for configuring or sizing a healthy platform (see splunk-ops), or for fixing a search that was never correct (see splunk-spl).
---

# Diagnosing a Splunk platform

Splunk instruments itself thoroughly. Almost every "it stopped working" question has a
concrete answer in `_internal`, `_audit` or `_introspection` — the difficulty is knowing
which of them holds it.

The failure mode to avoid is guessing at a cause and proposing a fix. Splunk problems
have a small number of causes that look identical from the user's side: "no data" can be
a dead forwarder, a blocked queue, a bad timestamp, a permissions change, or a search
that was always wrong. Fixing the wrong one wastes a maintenance window and erodes trust.

**Always measure before concluding.** Every section of this skill leads with the search
that establishes the fact, not with the remedy.

## Start by locating the failure

The user's symptom rarely names the layer. Map it first:

| Symptom | Likely layer | Reference file |
|---|---|---|
| No data at all from a source | Collection or forwarding | `ingestion.md` |
| Data arrives, but hours late | Queues, throughput throttle | `ingestion.md` |
| Data is there but `_time` is wrong | Parsing | `data-quality.md` |
| Events split oddly, fields missing | Parsing | `data-quality.md` |
| Search finds nothing it used to | Search, permissions, or parsing | `scheduler-search.md` |
| Alerts stopped firing | Scheduler | `scheduler-search.md` |
| Everything is slow | Search concurrency or indexer load | `scheduler-search.md` |
| Cluster warnings, buckets unsearchable | Clustering | `cluster-health.md` |

When the symptom is ambiguous, the fastest disambiguation is almost always: **is the
data in the index at all, and when did it arrive?**

```spl
index=<index> sourcetype=<sourcetype> earliest=-24h@h
| eval latency = _indextime - _time
| stats count, min(_time) AS oldest, max(_time) AS newest,
        max(_indextime) AS last_arrival, avg(latency) AS avg_latency_s
| eval oldest = strftime(oldest, "%F %T"),
       newest = strftime(newest, "%F %T"),
       last_arrival = strftime(last_arrival, "%F %T")
```

This one search separates most cases:

- **No results** → nothing indexed; go to `ingestion.md`.
- **`last_arrival` is recent but `newest` is old** → data arriving with wrong
  timestamps; go to `data-quality.md`.
- **`last_arrival` is old** → collection stopped; go to `ingestion.md`.
- **High `avg_latency_s`** → pipeline backlog; go to `ingestion.md`.
- **Everything normal** → the data is fine and the problem is in the search or
  permissions; go to `scheduler-search.md`.

## Absence does not alert

The most damaging Splunk failures are silent. A forwarder that dies produces no error —
it simply stops sending. A detection whose data source disappeared reports "no results",
which reads as "no threat". A scheduled search skipped under load logs one line in
`_internal` that nobody reads.

So when investigating, **check for absence explicitly**. "No errors in the logs" is not
evidence that things are working.

```spl
index=_internal source=*metrics.log group=tcpin_connections earliest=-24h
| stats latest(_time) AS last_seen BY hostname
| eval hours_silent = round((now() - last_seen)/3600, 1)
| where hours_silent > 2
| sort - hours_silent
```

## The internal indexes

| Index | Holds | Retention |
|---|---|---|
| `_internal` | `splunkd.log`, `metrics.log`, scheduler, web access | Usually 30 days |
| `_audit` | Search activity, config changes, logins | Usually longer |
| `_introspection` | Resource usage per process, KV store, disk | Usually 14 days |
| `_telemetry` | Usage instrumentation | Varies |

`_internal` is per-instance and forwarded to the indexers by default, so a search across
it covers the whole deployment. If a host is missing from `_internal`, that host is not
forwarding — which is itself the finding.

See `references/internal-indexes.md` for the sourcetypes and components worth knowing.

## Reference files

- **`references/internal-indexes.md`** — what lives where, key sourcetypes,
  `splunkd.log` components and what each one governs. Read first when unfamiliar with
  the internal data.
- **`references/ingestion.md`** — missing data, forwarder problems, blocked queues,
  throughput throttling, latency. Read for anything upstream of the index.
- **`references/scheduler-search.md`** — skipped and deferred searches, concurrency
  saturation, slow searches, alerts that stopped firing. Read for anything downstream.
- **`references/data-quality.md`** — wrong timestamps, event breaking, sourcetype
  misassignment, volume anomalies. Read when data is present but wrong.
- **`references/cluster-health.md`** — bucket fixups, unmet search factor, peer
  problems, bundle mismatches. Read for clustered deployments.

## Related skills

- **`splunk-ops`** — the configuration and procedures that fix what is diagnosed here.
- **`splunk-regex`** — parsing configuration, when the diagnosis lands on event breaking
  or timestamp extraction.
- **`splunk-spl`** — the search language used throughout, including the scheduling
  contract for detections.
- **`splunk-ucc-framework`** — when a modular input from a TA is the failing component.

## Output format

Lead with the diagnostic search, not the hypothesis. Say what each possible result
means, so the user can act without a second round trip.

When proposing a fix, state whether it addresses the cause or the symptom. Raising a
queue size when the indexer is I/O saturated moves the bottleneck; say so rather than
presenting it as a fix.

If the evidence does not identify a cause, say that and give the next measurement. A
confident wrong diagnosis on a production platform costs more than an honest "here is
what to check next".
