# Evidence recipes

Searches and REST calls that answer the recurring "what is actually there" questions
cheaply. All of them reduce on the server; none returns raw events in bulk.

Shell quoting: SPL is full of `"` and `$`. Put anything non-trivial in a file and pass
`@file.spl`, or use a quoted heredoc with `-`:

```bash
python3 scripts/splunk_api.py search - --earliest -24h@h <<'SPL'
index=web sourcetype="access_combined" status>=500
| stats count by host
SPL
```

## Discovery

**Which indexes and sourcetypes have data** — metadata only, fast on any volume:

```spl
| tstats count where index=* by index, sourcetype
| sort - count
```

`index=*` here means "every index the role can read", and `_internal`/`_audit` are
excluded unless named. Zero rows for an index the user expects means the role cannot
read it, or nothing arrived in the window — not that the index does not exist.
`rest /services/data/indexes --fields totalEventCount,currentDBSizeMB,maxTime` tells
the two apart for indexes the role can list.

**Which fields exist, and how often** — run on a sample, never on all events:

```spl
index=<index> sourcetype=<sourcetype>
| head 2000
| fieldsummary maxvals=5
| table field, count, distinct_count, values
```

`count` lower than the sample size means the field is present in only part of the
events. A field absent here may still exist in another app context (`--app`).

**What one event looks like** — to confirm a format before writing an extraction:

```spl
index=<index> sourcetype=<sourcetype> | head 3 | table _time, _raw
```

**Ingestion latency** (time between the event's timestamp and its indexing):

```spl
index=<index> sourcetype=<sourcetype>
| eval lag_s=_indextime-_time
| stats count, median(lag_s) AS median_lag, perc95(lag_s) AS p95_lag, max(lag_s) AS max_lag by host
| sort - p95_lag
```

A negative lag means timestamps in the future: a time-zone or parsing problem.

## The empty-result checklist

When a search returns nothing that should exist, check in this order and stop at the
first cause found:

1. **Window**: rerun the same SPL with a wider `--earliest`. Late data (`_indextime`
   much later than `_time`) is invisible to a window that ended before it arrived.
2. **Index access**: `| tstats count where index=<index>` with the same window. Zero
   there too, while the user sees data in Splunk Web, means the token's role cannot read
   the index — compare roles with `check`.
3. **App context**: rerun with `--app <the user's app>`. Eventtypes, tags, macros and
   search-time extractions may only exist there.
4. **Field existence**: replace the field filter with a raw-term filter on the value
   (`index=x "value"`); if events come back, the field name or its extraction is wrong,
   not the data.
5. **Spelling and case**: index names are lowercase; field names are case-sensitive;
   field values in `field=value` are not.

Report which step found the cause. If none did, say that, with the searches that ran.

## Reading job metadata

| Field | What it tells you |
|---|---|
| `result_count` vs `returned` | `returned` < `result_count`: output truncated to `--max-results`. Aggregate in SPL instead of raising the limit |
| `status: finalized` | The job was stopped at `--timeout`; results are partial. Never present partial counts as totals |
| `scan_count` vs `event_count` | Events read vs events matched. A ratio of 100:1 or worse means the filter is applied late (after a pipe, on a calculated field) — a performance finding for `splunk-spl` |
| `run_duration_s` | Wall time in Splunk, excluding the client's polling |
| `messages` | Splunk's warnings: subsearch truncation, unknown fields, lookup errors. A warning can make a correct-looking number wrong |

For a performance investigation, rerun the slow search with `--keep-job` and read
`rest /servicesNS/-/-/search/jobs/<sid> --fields runDuration,scanCount,eventCount,resultCount,performance --full`.
Kept jobs expire on their own; mention the sid so the user can inspect it in the Job
Inspector.

## Fetching definitions with `rest`

| What | Call |
|---|---|
| A dashboard's source | `rest /servicesNS/-/-/data/ui/views/<name> --fields eai:data,isDashboard --full` |
| Dashboards of an app | `rest /servicesNS/-/<app>/data/ui/views --param search=eai:acl.app=<app> --fields label,version --count 200` |
| A saved search's SPL and schedule | `rest /servicesNS/-/-/saved/searches/<name> --fields search,cron_schedule,dispatch.earliest_time,disabled` |
| A macro's definition | `rest /servicesNS/-/-/admin/macros/<name> --fields definition,args` |
| An index's settings | `rest /services/data/indexes/<index> --fields frozenTimePeriodInSecs,maxTotalDataSizeMB,homePath` |
| Server roles and version | `check`, or `rest /services/server/info` |

`-` in `/servicesNS/-/-/` means "any owner, any app". When two apps define an object
with the same name, the call returns both: compare their `app` and `sharing` before
deciding which one a search uses.

`--param search=...` filters server-side on any attribute, which is far cheaper than
fetching 200 entries and filtering them in the chat.

`eai:data` of a view is the dashboard source (Simple XML, or the Studio wrapper with its
JSON definition). It is long: fetch it with `--full` only for the one view needed.
