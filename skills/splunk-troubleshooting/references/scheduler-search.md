# Scheduler and search problems

## Contents

- [Alerts that stopped firing](#alerts-that-stopped-firing)
- [Skipped and deferred searches](#skipped-and-deferred-searches)
- [Concurrency saturation](#concurrency-saturation)
- [Spreading the schedule](#spreading-the-schedule)
- [A search that returns nothing it used to](#a-search-that-returns-nothing-it-used-to)
- [Slow searches](#slow-searches)
- [Search head resource problems](#search-head-resource-problems)

## Alerts that stopped firing

Four distinct causes, and they need different fixes. Check in this order:

**1. Is the search still running at all?**

```spl
index=_internal sourcetype=scheduler savedsearch_name="<name>" earliest=-7d@d
| stats count BY status
```

Statuses: `success`, `skipped`, `deferred`, `continued`, `delegated_remote_completion`.
A search that never appears is disabled, or its owner was removed.

**2. Is it running but finding nothing?**

```spl
index=_internal sourcetype=scheduler savedsearch_name="<name>" status=success earliest=-7d@d
| timechart span=1h max(result_count) AS results
```

Result count dropping to zero and staying there means the data changed, not the
scheduler. Go to `ingestion.md` or `data-quality.md` — the underlying source probably
stopped, or a field it depends on changed.

**3. Is it finding results but not alerting?** Then the trigger condition or throttling
is the issue:

```spl
| rest /services/saved/searches
| search title="<name>"
| table title, disabled, cron_schedule, dispatch.earliest_time, dispatch.latest_time,
        alert_type, alert_threshold, alert.suppress, alert.suppress.period,
        actions, eai:acl.owner
```

`alert.suppress` with a long period and a suppress-field set that never varies means one
alert fires and everything for the next N hours is suppressed. This looks exactly like
"alerts stopped".

**4. Is the alert action failing?**

```spl
index=_internal sourcetype=splunkd component=sendmodalert earliest=-7d@d
| stats count BY log_level, action, message
| sort - count
```

An email action failing on SMTP, or a webhook getting a 500, logs here and nowhere the
user will look. The search succeeds, the alert "fired", and nothing arrived.

## Skipped and deferred searches

```spl
index=_internal sourcetype=scheduler status IN (skipped, deferred) earliest=-24h@h
| stats count BY savedsearch_name, reason, app
| sort - count
```

Reasons and what they mean:

| Reason | Cause | Fix |
|---|---|---|
| *maximum number of concurrent...* | Platform concurrency limit reached | Spread the schedule, or add capacity |
| *max concurrent auto-summarization...* | Data model acceleration saturating | Stagger acceleration, review which models need it |
| *search returned an error* | The search itself failed | Run it manually |
| *user quota reached* | `srchJobsQuota` for the owner | Raise the role quota, or reassign ownership |
| *disabled* | Someone disabled it | Check `_audit` for who and when |

A skipped detection is a **coverage gap**, not a delay. The window it would have covered
is never re-run. On a security platform this means events passed through unexamined and
nobody was told.

Quantify the gap:

```spl
index=_internal sourcetype=scheduler status=skipped earliest=-30d@d
| stats count AS skips, dc(_time) AS occasions BY savedsearch_name
| sort - skips
```

Any security-relevant search in that list needs raising with whoever owns detection
coverage. It is also, in consulting terms, one of the more persuasive findings to
deliver — it is concrete, it is measurable, and nobody knew.

## Concurrency saturation

The limit is computed, not fixed:

```
max_concurrent = base_max_searches + (max_searches_per_cpu × cpu_cores)
```

Defaults: `base_max_searches = 6`, `max_searches_per_cpu = 1`. Scheduled searches are
capped at `max_searches_perc` (default 50%) of that total, leaving the rest for users.

Current state:

```spl
index=_internal sourcetype=splunkd component=SearchScheduler earliest=-24h@h
| timechart span=5m max(searches_running) AS running, max(searches_pending) AS pending
```

What is consuming the slots:

```spl
index=_audit action=search info=completed earliest=-24h@h
| eval type = if(isnotnull(savedsearch_name) AND savedsearch_name!="", "scheduled", "ad_hoc")
| stats count, sum(total_run_time) AS total_seconds BY type
```

Long-running searches occupying slots:

```spl
index=_audit action=search info=completed earliest=-24h@h total_run_time>300
| table _time, user, savedsearch_name, total_run_time, scan_count, event_count
| sort - total_run_time
| head 20
```

Before raising the limits: they exist to stop the search head thrashing. On a host
already at high CPU, raising them makes every search slower rather than running more.
Confirm headroom first:

```spl
index=_introspection component=PerProcess data.process_type=search earliest=-4h
| timechart span=5m sum(data.pct_cpu) AS total_search_cpu BY host
```

## Spreading the schedule

Most concurrency problems are scheduling problems, not capacity problems. Everything
lands on the hour because that is what people type.

```spl
| rest /services/saved/searches
| search is_scheduled=1
| rex field=cron_schedule "^(?<minute>\S+)\s+(?<hour>\S+)"
| stats count BY minute
| sort - count
```

A large count at `0` is the finding. Fixes, in order of preference:

1. **Distribute the cron minutes.** Move searches to `3 * * * *`, `7 * * * *`, and so
   on. Free, immediate, and usually sufficient.
2. **Enable schedule windows.** `schedule_window` lets the scheduler delay a search to a
   less contended moment. Appropriate for reports, not for detections where the window
   must align to the schedule.
3. **Review the frequency.** A search running every 5 minutes over a 24-hour range is
   almost always wrong — check that the time range matches the interval (see
   `splunk-spl/references/detection.md`).
4. **Set priority** on searches that must not be skipped.

Also worth checking: `cron_schedule` of `*/1 * * * *` on something that takes 90 seconds
guarantees permanent overlap and skipping.

## A search that returns nothing it used to

Work down this list:

**1. Did the data stop?**

```spl
index=<index> sourcetype=<sourcetype> earliest=-7d@d
| timechart span=1h count
```

**2. Did a field change?** A renamed or newly-null field breaks a `where` or `stats BY`
silently:

```spl
index=<index> earliest=-7d@d
| eval has_field = if(isnull(<field>), "missing", "present")
| timechart span=1h count BY has_field
```

A transition from `present` to `missing` at a specific hour dates the change — then
`_audit` says what happened at that hour.

**3. Did the configuration change?**

```spl
index=_audit action=edit_* earliest=-30d@d
| table _time, user, action, object
| sort - _time
```

**4. Did permissions change?** A role losing `srchIndexesAllowed` on an index makes the
search return nothing for that user, and everything for an admin testing it. If the
search works for you and not for them, this is why.

**5. Is `summariesonly=t` the cause?** For `tstats` on an accelerated data model, a
search over a range outside the acceleration window returns nothing with no error. See
`splunk-spl/references/tstats-datamodels.md`.

**6. Was the search always wrong?** Check whether it ever returned results:

```spl
index=_internal sourcetype=scheduler savedsearch_name="<name>" earliest=-30d@d
| timechart span=1d max(result_count)
```

## Slow searches

The ratio that identifies the problem:

```spl
index=_audit action=search info=completed earliest=-24h@h
| eval efficiency = round(event_count / scan_count * 100, 2)
| where scan_count > 100000
| table _time, user, savedsearch_name, total_run_time, scan_count, event_count, efficiency
| sort - total_run_time
| head 20
```

Low `efficiency` means the search scans far more than it returns — filtering happens too
late. That is a search problem, and `splunk-spl/references/performance.md` covers the
rewrite.

High `total_run_time` with high efficiency means the search is doing legitimate work on
a lot of data — that is a capacity question, not a search one.

The Job Inspector gives the per-command breakdown for a single search, which is the
fastest way to find which command dominates. `command.search.rawdata` high means disk;
`command.search.index` high means the index lookup itself; a specific `command.rex` or
`command.join` high names the culprit directly.

## Search head resource problems

```spl
index=_introspection component=Hostwide earliest=-4h
| timechart span=5m avg(data.cpu_user_pct) AS user_cpu, avg(data.cpu_system_pct) AS sys_cpu BY host
```

Dispatch directory growth is a frequently missed cause of search head degradation —
artifacts from completed searches accumulate:

```spl
index=_introspection component=DiskObjects earliest=-1h
| search data.path="*dispatch*"
| stats latest(data.size) AS size_bytes BY host, data.path
| eval size_gb = round(size_bytes/1024/1024/1024, 2)
| sort - size_gb
```

Also check the KV store on a search head cluster — a KV store in a bad state degrades
the whole cluster in ways that look like general slowness:

```bash
splunk show kvstore-status
```
