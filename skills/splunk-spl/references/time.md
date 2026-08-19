# Time in SPL

Time is where "the numbers look wrong" almost always comes from. Nothing errors —
the counts are just quietly incorrect.

## Contents

- [Time modifiers and snapping](#time-modifiers-and-snapping)
- [_time vs _indextime](#_time-vs-_indextime)
- [Indexing latency and scheduled searches](#indexing-latency-and-scheduled-searches)
- [timechart, bin and span](#timechart-bin-and-span)
- [Timezones](#timezones)
- [Time functions in eval](#time-functions-in-eval)
- [Comparing periods](#comparing-periods)

## Time modifiers and snapping

Syntax: `[+|-]<number><unit>@<snap_unit>`

| Expression | Meaning |
|---|---|
| `-24h` | exactly 24 hours ago, to the second |
| `-24h@h` | 24 hours ago, snapped down to the hour |
| `@d` | start of today |
| `-1d@d` | start of yesterday |
| `-7d@w0` | start of the week 7 days ago (w0 = Sunday) |
| `-1mon@mon` | start of last month |
| `@d+9h` | 09:00 today |

**Always snap.** Two reasons, and the second matters more than people expect:

1. Snapped ranges are stable — the same search run twice in the same hour covers
   the same window, so results are reproducible and comparable.
2. Splunk can reuse cached results for snapped ranges. Unsnapped ranges recompute
   every time.

The standard "yesterday" window is `earliest=-1d@d latest=@d`. Writing
`earliest=-1d latest=now` gives a rolling 24 hours, which is a different question
and rarely the one asked.

Time modifiers in the base search are far cheaper than `| where _time > ...` after
it — the former prunes buckets, the latter reads them all first.

## _time vs _indextime

- `_time` — when the event *happened*, parsed from the raw event.
- `_indextime` — when Splunk *wrote* it, always present, not extracted by default.

They differ by the ingestion latency, which can be seconds or hours (batch
forwarders, API pulls, misconfigured timezone on the source).

This matters because **a scheduled search filters on `_time`**. An event that
happened at 09:58 but arrived at 10:05 is missed by a search running at 10:00 over
`-1h@h to @h` — and will never be picked up, because the next run covers a later
window.

Inspect latency before designing a schedule:

```spl
index=<index> earliest=-24h@h
| eval latency = _indextime - _time
| stats min(latency), avg(latency), max(latency), p95(latency) BY sourcetype
```

To surface `_indextime` in results: `| eval indexed = strftime(_indextime, "%F %T")`.

## Indexing latency and scheduled searches

Three ways to handle latency, in order of preference:

1. **Delay the schedule.** Run at 10:05 for the 09:00–10:00 window. In a saved
   search, use a cron of `5 * * * *` with `earliest=-65m@h latest=-5m@h`.
2. **Overlap the window** and deduplicate downstream. Covers late arrivals at the
   cost of possible double-counting — only acceptable if the consumer dedups.
3. **Search on `_indextime`** instead, for detections where "when we learned about
   it" is the right semantic:

```spl
index=<index> earliest=-1h latest=now
| where _indextime >= relative_time(now(), "-1h@h")
    AND _indextime < relative_time(now(), "@h")
```

Note the base search still needs a generous `_time` range for the bucket pruning to
find the events at all — filtering on `_indextime` alone doesn't select buckets.

## timechart, bin and span

`timechart` implicitly buckets `_time` and limits series count:

```spl
index=web earliest=-7d@d
| timechart span=1h count BY status limit=10 useother=t
```

- **`limit=10` is the default.** Series beyond the top 10 are collapsed into
  `OTHER`, or dropped if `useother=f`. `limit=0` keeps all — potentially a very
  wide table.
- **Without `span`, Splunk picks one** based on the range, so the same search over
  different ranges silently changes granularity. Set it explicitly whenever the
  output feeds anything downstream.
- `span=1mon`, `span=1w`, `span=1d@d` behave differently around DST and month
  boundaries — `1mon` is calendar-aware, `30d` is not.

`bin` (alias `bucket`) does the bucketing without the charting, which is what you
want when you need further aggregation:

```spl
index=web earliest=-7d@d
| bin _time span=1h
| stats dc(src_ip) AS uniques BY _time, status
| stats avg(uniques) AS avg_hourly BY status
```

A common bug: `timechart dc(user)` over a day, then summing the hourly values to
get "daily unique users". Distinct counts don't sum. Use a separate `stats
dc(user)` over the full range.

## Timezones

`_time` is stored as epoch, so it is timezone-neutral in storage. Everything else
isn't:

- **Display and snapping use the *user's* timezone preference** (Account settings),
  not the server's. `@d` means midnight in the user's TZ. Two analysts running the
  same saved search interactively can get different windows.
- **Scheduled searches use the timezone of the search's owner**, or the app/server
  default. Set it explicitly on the saved search when the boundary matters (daily
  reports, compliance windows).
- **Events with no timezone in the raw text** get the forwarder's or indexer's TZ,
  applied via `props.conf TZ`. Wrong TZ config here shifts `_time` by whole hours
  and makes every time-based search subtly wrong.

Symptom to recognize: counts that are correct in total but shifted by a constant
number of hours, or a daily report that always misses the first hour.

## Time functions in eval

```spl
| eval now_epoch = now()                                   
| eval readable = strftime(_time, "%Y-%m-%d %H:%M:%S")     
| eval epoch    = strptime(datestring, "%d/%b/%Y:%H:%M:%S")
| eval day      = strftime(_time, "%A")                    
| eval hour     = strftime(_time, "%H")                    
| eval start    = relative_time(now(), "-7d@d")            
| eval age_days = round((now() - _time) / 86400, 1)        
```

Points that cause silent errors:

- `strptime` returns null if the format doesn't match exactly. Null propagates
  through subsequent `eval`s and the row quietly becomes useless. Check with
  `| where isnull(epoch)` when parsing custom timestamps.
- `now()` is evaluated once at search start, `time()` per event — use `now()` for
  consistency across a result set.
- Comparing a `strftime` output (a string) numerically doesn't work:
  `| where strftime(_time,"%H") > 18` compares strings. Use
  `| eval h = tonumber(strftime(_time,"%H")) | where h > 18`.

## Comparing periods

`timewrap` is the purpose-built tool:

```spl
index=web earliest=-28d@d latest=@d
| timechart span=1d count
| timewrap 7d series=short
```

For arbitrary comparisons, bucket by period explicitly:

```spl
index=web earliest=-14d@d latest=@d
| eval period = if(_time >= relative_time(now(), "-7d@d"), "current", "previous")
| stats count BY period, status
| xyseries status, period, count
| eval delta_pct = round(((current - previous) / previous) * 100, 1)
```

Make sure both periods are complete. Comparing a partial current day against a full
previous day produces an alarming and meaningless drop — snap `latest=@d` so the
current period is closed.
