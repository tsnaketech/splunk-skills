# Detection and correlation searches

A detection is a search that runs unattended, on a schedule, and whose silence is
interpreted as "nothing happened". That makes silent failure the dominant risk —
higher than false positives, because a false positive gets investigated and a
silent gap does not.

## Contents

- [The scheduling contract](#the-scheduling-contract)
- [Structure of a detection](#structure-of-a-detection)
- [Baselining and thresholds](#baselining-and-thresholds)
- [Tuning without editing the search](#tuning-without-editing-the-search)
- [Throttling and suppression](#throttling-and-suppression)
- [Risk-based alerting](#risk-based-alerting)
- [Before deploying](#before-deploying)

## The scheduling contract

Window and cron must match exactly, with allowance for latency.

| Cron | Time range | Covers |
|---|---|---|
| `*/5 * * * *` | `-5m@m` to `@m` | every 5 minutes, no gap, no overlap |
| `5 * * * *` | `-65m@h` to `-5m@h` | hourly, 5 min latency allowance |
| `0 6 * * *` | `-1d@d` to `@d` | full previous day |

Failure modes to check for in any scheduled search:

- **Gap** — window shorter than the interval. Events between runs are never seen.
- **Overlap without dedup** — the same event alerts twice.
- **Unsnapped window** — `-1h` instead of `-1h@h` drifts with execution time and
  overlaps or gaps unpredictably as the scheduler skews.
- **Latency exceeding the buffer** — see `references/time.md`. Measure it; don't
  assume.

Use `cron_schedule` with a non-zero minute for hourly searches. Everything
scheduled at `0 * * * *` contends for the same scheduler slots, and searches get
skipped under load — which shows up as a silent detection gap.

Monitor for skipped searches; they are invisible otherwise:

```spl
index=_internal sourcetype=scheduler status=skipped OR status=deferred
| stats count BY savedsearch_name, reason
| sort - count
```

## Structure of a detection

A maintainable detection has these stages in order:

```spl
| tstats summariesonly=t allow_old_summaries=t
    count, min(_time) AS firstTime, max(_time) AS lastTime
    FROM datamodel=Authentication
    WHERE nodename=Authentication.Failed_Authentication
      earliest=-65m@h latest=-5m@h
    BY Authentication.user, Authentication.src, Authentication.dest

| rename "Authentication.*" AS "*"

```comment("Exclusions — maintained in a lookup, not inline")```
| lookup auth_detection_exclusions user OUTPUT exclusion_reason
| where isnull(exclusion_reason)

```comment("Detection logic")```
| where count >= 10

```comment("Context for the analyst")```
| eval firstTime = strftime(firstTime, "%F %T"),
       lastTime  = strftime(lastTime,  "%F %T")
| lookup asset_inventory ip AS src OUTPUT owner, criticality
| table firstTime, lastTime, user, src, dest, count, owner, criticality
```

Principles behind that shape:

- **Aggregate before filtering on the aggregate** — thresholds apply to `stats`
  output, so use `where`, not `search`.
- **Always emit `firstTime`/`lastTime`** — an analyst's first question is when, and
  without it they have to reconstruct the window by hand.
- **Enrich at the end**, on the small result set, not on raw events.
- **Exclusions in a lookup**, never inline — see below.

## Baselining and thresholds

A static threshold is a guess. Two better approaches:

**Statistical, computed at search time:**

```spl
| tstats count FROM datamodel=Web WHERE earliest=-30d@d BY Web.src _time span=1d
| rename "Web.*" AS "*"
| stats avg(count) AS avg, stdev(count) AS stdev BY src
| eval threshold = avg + (3 * stdev)
```

Beware: standard deviation assumes roughly normal distribution. Most security
telemetry is heavily skewed, so `avg + 3*stdev` produces either constant alerts or
none. `median` with `p95`/`p99` is usually more robust:

```spl
| stats median(count) AS med, p95(count) AS p95 BY src
| where count > p95 AND count > med * 3
```

**Baseline stored in a lookup**, computed by a separate daily search and read by
the detection. This keeps the detection fast and makes the baseline auditable.

Always require a minimum absolute volume alongside any relative threshold — "300%
above baseline" on a baseline of 1 event is noise.

## Tuning without editing the search

Exclusions belong in lookups. Editing SPL to add an exception means a change
request, a version bump, and no audit trail of why the exception exists.

```spl
| lookup detection_exclusions_auth user, src OUTPUT reason, expires
| where isnull(reason) OR (isnotnull(expires) AND now() > strptime(expires, "%F"))
```

Adding an expiry column matters — untracked permanent exclusions accumulate until
the detection covers nothing. Expired entries automatically come back into scope.

Macros serve the same purpose for shared logic:

```spl
`comment("defined once, used by every detection")`
| search `known_service_accounts`
```

## Throttling and suppression

Configured on the saved search, not in SPL:

- **`alert.suppress = 1`** with `alert.suppress.fields = user,src` and
  `alert.suppress.period = 24h` — one alert per unique combination per period.
- Choose the suppress fields to match the entity being alerted on. Suppressing on
  too few fields hides genuinely distinct incidents; on too many, suppression never
  triggers.

Suppression is not deduplication. If the search window overlaps, the same event can
produce alerts under different field combinations. Fix the window rather than
relying on suppression.

## Risk-based alerting

Rather than alerting per detection, contribute risk scores and alert on
accumulation. This cuts volume substantially and surfaces multi-signal patterns
that individual detections miss.

Detections write risk instead of alerting:

```spl
... detection logic ...
| eval risk_score = 20,
       risk_object = user,
       risk_object_type = "user",
       risk_message = "Multiple failed authentications from " . src
| collect index=risk
```

A single aggregation search then alerts:

```spl
| tstats sum(All_Risk.calculated_risk_score) AS total_risk,
         dc(All_Risk.risk_message) AS distinct_detections
    FROM datamodel=Risk.All_Risk
    WHERE earliest=-24h@h
    BY All_Risk.risk_object
| rename "All_Risk.*" AS "*"
| where total_risk > 100 AND distinct_detections >= 3
```

Requiring multiple *distinct* detections, not just a score total, is what filters
out one noisy rule firing repeatedly.

## Before deploying

Run through this every time:

1. **Back-test over 30 days** with the same logic but a wide time range. How many
   alerts would it have produced? More than a handful per day is not deployable.
2. **Confirm it can fire at all** — relax the threshold until it returns results.
   A detection that has never returned a row has not been tested.
3. **Check `summariesonly`** against the acceleration window (see
   `references/tstats-datamodels.md`). This silently zeroes out detections.
4. **Verify field coverage** — is the field present on all relevant sourcetypes, or
   only one?
5. **Measure runtime** against the schedule. A search taking 4 minutes on a 5-minute
   cron will be skipped under load.
6. **Confirm the window matches the cron**, with latency allowance.
7. **Write down what an analyst should do** when it fires. A detection with no
   response procedure generates work, not security.

Document the detection's assumptions in its description field — data sources
required, why the threshold is what it is, known blind spots. The person tuning it
in eighteen months will not be you.
