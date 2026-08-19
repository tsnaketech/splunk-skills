# Data quality problems

Data is arriving, but it is wrong: bad timestamps, badly split events, the wrong
sourcetype, or a volume that changed without anyone saying so.

Most of these are parsing problems, and **parsing is applied at index time** — fixing
the configuration does nothing for the events already written. Say so when proposing a
fix. See `splunk-regex/references/index-time.md` for the configuration itself.

## Contents

- [Wrong timestamps](#wrong-timestamps)
- [Events dated in the future](#events-dated-in-the-future)
- [Event breaking problems](#event-breaking-problems)
- [Truncated events](#truncated-events)
- [Sourcetype misassignment](#sourcetype-misassignment)
- [Volume anomalies](#volume-anomalies)
- [Duplicate events](#duplicate-events)

## Wrong timestamps

The symptom is usually indirect: counts that look wrong, a dashboard missing the last
hour, or a detection that never fires.

Detect the shift:

```spl
index=<index> sourcetype=<sourcetype> earliest=-24h@h
| eval latency = _indextime - _time
| stats min(latency) AS min_s, avg(latency) AS avg_s, max(latency) AS max_s BY sourcetype, host
| eval avg_h = round(avg_s/3600, 1)
```

A constant offset of a whole number of hours is a timezone problem. A negative latency
means events dated in the future.

Parsing failures are logged:

```spl
index=_internal sourcetype=splunkd component=DateParserVerbose earliest=-24h
| stats count BY host, message
| sort - count
```

Two messages matter:

- *Failed to parse timestamp* — Splunk fell back to the current time, or to the previous
  event's time. Every affected event has a wrong `_time`.
- *Accepted time format has changed* — the source's format shifted, and Splunk is
  guessing differently than before.

The fix is explicit timestamp configuration on the sourcetype:

```ini
[my:sourcetype]
TIME_PREFIX = ^\[
TIME_FORMAT = %Y-%m-%dT%H:%M:%S.%3N%z
MAX_TIMESTAMP_LOOKAHEAD = 32
TZ = Europe/Paris
```

`TZ` is the one to set when the raw event carries no timezone — otherwise the indexer's
timezone applies, which is rarely the source's. This is the usual cause of a constant
whole-hour offset, and it changes twice a year with DST if left unset.

## Events dated in the future

Worth its own section because of a consequence people miss: **a bucket is frozen based
on its newest event.** A single event dated 2038 pins its whole bucket permanently,
defeating retention.

```spl
index=* earliest=now latest=+10y
| stats count, min(_time) AS earliest_future, max(_time) AS furthest BY index, sourcetype
| eval earliest_future = strftime(earliest_future, "%F"), furthest = strftime(furthest, "%F")
```

Any results at all are a problem. Check whether it has already affected buckets:

```spl
| dbinspect index=<index>
| eval end = strftime(endEpoch, "%F")
| where endEpoch > now()
| table bucketId, state, end, sizeOnDiskMB
```

Causes: a misparsed timestamp (day/month inversion is common), a source with a wrong
clock, or a `TIME_FORMAT` matching the wrong part of the line.

Prevent it at ingest:

```ini
[my:sourcetype]
MAX_DAYS_HENCE = 2
MAX_DAYS_AGO = 30
```

These bound what Splunk will accept and fall back to index time otherwise.

## Event breaking problems

Two symptoms, one cause:

- **One logical record split across many events** — a Java stack trace becoming twenty
  events.
- **Many records merged into one event** — a whole file arriving as a single event.

Quantify before configuring:

```spl
index=<index> sourcetype=<sourcetype> earliest=-1h
| eval line_count = 1 + len(_raw) - len(replace(_raw, "\n", ""))
| stats count, avg(line_count) AS avg_lines, max(line_count) AS max_lines BY sourcetype
```

```spl
index=_internal sourcetype=splunkd component IN (LineBreakingProcessor, AggregatorMiningProcessor) earliest=-24h
| stats count BY host, message
| sort - count
```

The fix is `LINE_BREAKER` with `SHOULD_LINEMERGE = false`. The critical detail — that
the text captured in group 1 is *discarded* — is in `splunk-regex/references/index-time.md`.
Getting that wrong produces events that are still split incorrectly, just differently.

## Truncated events

`TRUNCATE` defaults to 10000 bytes and cuts silently:

```spl
index=_internal sourcetype=splunkd component=LineBreakingProcessor earliest=-24h
| search "*Truncating*"
| stats count BY host, data_sourcetype
```

Or by measuring:

```spl
index=<index> sourcetype=<sourcetype> earliest=-1h
| eval len = len(_raw)
| stats count, max(len) AS max_len, p95(len) AS p95_len BY sourcetype
```

A `max_len` sitting exactly at the configured limit is the signature. Consequence worth
stating: any field extraction targeting text past the truncation point can never match,
because the text was never indexed. An extraction that "doesn't work" on long events and
works on short ones is this, not the regex.

## Sourcetype misassignment

```spl
| metadata type=sourcetypes index=<index>
| eval last = strftime(lastTime, "%F %T"), first = strftime(firstTime, "%F %T")
| table sourcetype, totalCount, first, last
| sort - totalCount
```

Signals of a problem:

- Sourcetypes named `<something>-too_small` — Splunk's automatic classification gave up
  and invented one. Always worth investigating.
- Sourcetypes with a numeric suffix (`syslog-2`) — automatic disambiguation.
- Two sourcetypes that should be one, from the same source.

```spl
index=<index> sourcetype=*too_small* earliest=-24h
| stats count BY sourcetype, source, host
```

Automatic sourcetype assignment happens when `inputs.conf` does not set one explicitly.
Always set it explicitly — relying on classification produces sourcetypes that change
over time and break every extraction bound to them.

Overriding a sourcetype after the fact is possible at index time via `transforms.conf`
with `DEST_KEY = MetaData:Sourcetype`, but only for new data.

## Volume anomalies

A source that halved its volume without anyone noticing is a common and consequential
finding.

Per sourcetype over 30 days, with a deviation check:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-30d@d
| eval gb = b/1024/1024/1024
| timechart span=1d sum(gb) BY st limit=15
```

Automated detection of a drop:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-30d@d latest=@d
| eval gb = b/1024/1024/1024
| bin _time span=1d
| stats sum(gb) AS daily_gb BY _time, st
| stats avg(daily_gb) AS avg_gb, stdev(daily_gb) AS stdev_gb,
        latest(daily_gb) AS today_gb BY st
| eval drop_pct = round((avg_gb - today_gb) / avg_gb * 100, 1)
| where avg_gb > 1 AND drop_pct > 50
| sort - drop_pct
```

The `avg_gb > 1` guard matters — a low-volume sourcetype fluctuating between 0.01 and
0.05 GB will otherwise dominate the results with meaningless percentages.

Host-level disappearance, which volume totals can hide:

```spl
| metadata type=hosts index=<index>
| eval hours_silent = round((now() - lastTime)/3600, 1)
| where hours_silent > 24
| eval last = strftime(lastTime, "%F %T")
| table host, totalCount, last, hours_silent
| sort - hours_silent
```

## Duplicate events

```spl
index=<index> sourcetype=<sourcetype> earliest=-1h
| stats count BY _raw
| where count > 1
| sort - count
| head 20
```

Genuine duplicates in the source will show a low multiplier and vary; ingestion
duplicates usually show an exact factor (everything doubled) across the board.

Causes, in rough order of frequency:

- **The same file monitored by two inputs** — often one in a TA and one added manually.
  `btool inputs list --debug` shows both.
- **A file re-read after fishbucket loss** — the forwarder's fishbucket was cleared or
  the host was rebuilt, so everything is read from the start.
- **`crcSalt = <SOURCE>` added after the fact**, changing the identity of already-read
  files.
- **A forwarder sending to two indexers non-load-balanced** — a `tcpout` misconfiguration
  where both are targets rather than alternatives.
- **A heavy forwarder cloning output** (`_TCP_ROUTING` to two groups) deliberately, and
  both landing in the same index.

Checking for double monitoring:

```bash
splunk btool inputs list --debug | grep -B2 -A5 "<path>"
```

Deduplicating after the fact is not really possible — `| dedup` hides duplicates at
search time but the licence was already consumed and the index still holds them. Fixing
the input and letting retention age the duplicates out is usually the only practical
path, which is worth stating plainly rather than implying a cleanup exists.
