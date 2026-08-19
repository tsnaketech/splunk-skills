# Capacity and licensing

Splunk licensing and pricing have changed repeatedly across recent versions and differ
between Enterprise and Cloud. **Verify the actual licence model in force** before giving
cost or capacity advice — do not assume the ingest-volume model still applies to a given
customer.

## Contents

- [Measuring what is actually ingested](#measuring-what-is-actually-ingested)
- [The ingest licence model](#the-ingest-licence-model)
- [Reducing licence consumption](#reducing-licence-consumption)
- [Sizing indexers](#sizing-indexers)
- [Search concurrency](#search-concurrency)
- [Sizing search heads](#sizing-search-heads)
- [Storage planning](#storage-planning)
- [Answering "can this platform handle X"](#answering-can-this-platform-handle-x)

## Measuring what is actually ingested

Everything starts here. Guessing at volume is how platforms end up wrongly sized.

Daily volume overall, last 30 days:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-30d@d
| eval gb = b/1024/1024/1024
| timechart span=1d sum(gb) AS daily_gb
```

Per index, to see where it goes:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-30d@d
| eval gb = b/1024/1024/1024
| stats sum(gb) AS total_gb BY idx
| eventstats sum(total_gb) AS grand_total
| eval pct = round(total_gb / grand_total * 100, 1)
| sort - total_gb
```

Per sourcetype, which is what you actually act on:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-7d@d
| eval gb = b/1024/1024/1024
| stats sum(gb) AS gb BY st, idx
| sort - gb
| head 20
```

Growth trend — the number that matters for planning:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-90d@d
| eval gb = b/1024/1024/1024
| timechart span=1d sum(gb) AS daily_gb
| trendline sma7(daily_gb) AS moving_avg
```

Note that `license_usage.log` on a licence manager aggregates the whole deployment; on
a standalone instance it is that instance only.

## The ingest licence model

Where it applies, the classic model meters **daily indexed volume**, measured on the raw
data before compression, reset at midnight in the licence manager's timezone.

What does and does not count:

- **Counts**: raw event data indexed into normal indexes.
- **Does not count**: internal indexes (`_internal`, `_audit`, `_introspection`),
  replicated bucket copies (replication is free), most metadata.

Historically, exceeding the entitlement produced warnings, and repeated violations
within a rolling window blocked searching. Recent versions handle this far less
punitively. **Check the behaviour for the deployed version** rather than repeating the
old "5 warnings in 30 days blocks search" rule, which no longer universally holds.

Current licence state:

```spl
| rest /services/licenser/pools
| table title, stack_id, quota, used_bytes
| eval quota_gb = round(quota/1024/1024/1024, 1), used_gb = round(used_bytes/1024/1024/1024, 1)
```

Warnings history:

```spl
index=_internal source=*license_usage.log type=RolloverSummary earliest=-30d@d
| eval gb = stacksz/1024/1024/1024
| table _time, slave, pool, gb
```

## Reducing licence consumption

In order of effectiveness, and all of them measurable before deploying:

**1. Drop what nobody searches.** Route noise to `nullQueue` at index time — health
checks, debug chatter, heartbeats. See `splunk-regex/references/index-time.md` for the
mechanism and the dry-run search that counts what would be dropped before it is.

**2. Filter at the source.** Not collecting is cheaper than collecting and discarding.
Adjust the log level on the source, or the monitor stanza's `whitelist`/`blacklist`.

**3. Trim the raw event.** `SEDCMD` at index time can strip verbose padding — long
static prefixes, repeated headers. Only worth it on very high-volume sourcetypes, and it
is destructive.

**4. Use metrics indexes** for numeric telemetry. Metrics are dramatically cheaper per
data point than events for time series that are only ever aggregated.

**5. Ingest Actions**, in versions that have it, provides a UI for filtering, masking
and routing at ingest without hand-editing transforms — worth checking availability
before writing conf by hand.

Find the candidates:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-7d@d
| eval gb = b/1024/1024/1024
| stats sum(gb) AS ingested_gb BY st
| sort - ingested_gb
| head 20
```

Then cross-reference against what is actually searched — a sourcetype with high volume
and no searches over 90 days is the obvious candidate:

```spl
index=_audit action=search info=completed earliest=-90d@d
| rex field=search "sourcetype\s*=\s*\"?(?<st>[^\s\"]+)"
| stats count BY st
```

That comparison — expensive to ingest, never searched — is often the single most
valuable piece of analysis a consultant delivers on an inherited platform.

## Sizing indexers

The reference specification Splunk uses for planning is roughly 12 CPU cores, 12 GB RAM,
and storage capable of **800+ sustained IOPS**. Guidance around ingest per indexer has
moved upward with hardware generations, and it varies enormously with data type and
search load.

Rather than quoting a number, size against the two constraints that actually bind:

- **IOPS, not capacity.** Splunk indexers are I/O bound. Spinning disk or a
  network-attached store with low IOPS will bottleneck long before CPU does. This is the
  single most common under-specification.
- **Search load, not just ingest.** An indexer serving many concurrent searches over
  large ranges needs headroom that an ingest-only calculation misses.

Check whether the existing tier is coping:

```spl
index=_introspection component=PerProcess earliest=-24h@h
| search data.process_type=indexer
| timechart span=10m avg(data.pct_cpu) AS cpu BY host
```

```spl
index=_internal source=*metrics.log group=thruput name=index_thruput earliest=-24h@h
| timechart span=5m avg(instantaneous_kbps) AS kbps BY host
```

## Search concurrency

The limit that users actually hit, and it is computed rather than fixed:

```
max_concurrent = base_max_searches + (max_searches_per_cpu × cpu_cores)
```

Defaults in `limits.conf`: `base_max_searches = 6`, `max_searches_per_cpu = 1`. So a
16-core search head allows roughly 22 concurrent searches.

Scheduled searches get a share of that, governed by `max_searches_perc` (default 50%).
The rest is reserved for ad hoc users — which is why a platform can refuse to run a
scheduled search while looking half idle.

```ini
# limits.conf on the search head
[search]
base_max_searches = 6
max_searches_per_cpu = 1

[scheduler]
max_searches_perc = 50
```

Before raising these: the limits exist to stop the search head thrashing. Raising them
on an already-saturated host makes every search slower rather than running more. Confirm
CPU headroom first, and prefer redistributing the schedule (see
`splunk-troubleshooting/references/scheduler-search.md`).

Current usage:

```spl
index=_internal sourcetype=splunkd component=SearchScheduler earliest=-24h@h
| timechart span=5m max(searches_running) AS running, max(searches_pending) AS pending
```

## Sizing search heads

Driven by concurrent searches, not by data volume. Rough drivers:

- Number of simultaneous interactive users
- Number and frequency of scheduled searches and dashboards with auto-refresh
- Search complexity — `stats` on large result sets is search-head work

A search head cluster needs a minimum of three members for quorum. Scaling out adds
concurrency capacity; it does not make an individual search faster.

## Storage planning

```
raw_daily_GB × retention_days × on_disk_ratio × replication_multiplier
```

- **`on_disk_ratio`** — commonly around 0.5 (15% compressed raw + ~35% tsidx), but
  measure it on the real data rather than assuming. See
  `references/indexes-buckets.md` for the `dbinspect` search that gives the actual
  ratio.
- **`replication_multiplier`** — RF for the raw data, plus additional tsidx copies for
  SF above 1.

Add headroom for growth and for the fact that a full disk stops indexing. Sizing volumes
to ~80% of the filesystem is the usual practice.

## Answering "can this platform handle X"

The question is usually asked without data. Turn it into three measurements before
answering:

1. **Current ingest and its trend** — the `license_usage.log` searches above.
2. **Current indexer headroom** — CPU and I/O during peak, not average.
3. **Current search concurrency against the limit** — how often searches queue today.

Then state the constraint that binds first. It is rarely storage capacity; it is usually
IOPS or search concurrency. An answer that names the binding constraint and shows the
measurement behind it is worth considerably more than a number.
