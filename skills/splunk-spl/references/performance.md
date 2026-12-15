# SPL performance

Most slow searches are slow for one of five reasons. Check them in this order — the
first two account for the majority.

## Contents

- [The five causes](#the-five-causes)
- [Streaming vs non-streaming](#streaming-vs-non-streaming)
- [Subsearch limits](#subsearch-limits)
- [transaction](#transaction)
- [Field filters that never reach the index](#field-filters-that-never-reach-the-index)
- [TERM and segmentation](#term-and-segmentation)
- [Memory limits that truncate silently](#memory-limits-that-truncate-silently)
- [The rest command](#the-rest-command)
- [Per-event evals that belong after stats](#per-event-evals-that-belong-after-stats)
- [Expensive wrapper macros](#expensive-wrapper-macros)
- [Measuring instead of guessing](#measuring-instead-of-guessing)

## The five causes

1. **Unbounded or unsnapped time range.** `earliest=-24h` recomputes on every run
   and never hits cache; `earliest=-24h@h` does. An unbounded search reads all
   time. This is the cheapest fix and the most commonly missed.
2. **Filtering after the first pipe.** `index=x | search status=404` reads and
   decompresses every event, then discards most. `index=x status=404` filters at
   the indexer. Move every filter you can into the base search — but a base-search
   filter on a calculated field or an alias does not reach the index either, see
   [below](#field-filters-that-never-reach-the-index).
3. **Non-streaming commands early.** Anything after a `stats`/`sort`/`dedup` runs
   on the search head only, single-threaded, on the full intermediate result set.
4. **Fields not pruned.** Every field travels from indexer to search head. `| fields
   src, dest, user` right after the base search often halves the runtime on wide
   sourcetypes.
5. **`join` / `transaction` / `mvexpand`** — see below and
   `references/joins-lookups.md`.

## Streaming vs non-streaming

This distinction decides where work happens and therefore how it scales.

| Type | Commands | Where it runs |
|---|---|---|
| Streaming | `eval`, `where`, `rex`, `fields`, `rename`, `search`, `lookup` | Distributed, on indexers |
| Transforming | `stats`, `chart`, `timechart`, `top`, `rare` | Map on indexers, reduce on search head |
| Non-streaming | `sort`, `dedup`, `head` (in some forms), `transaction`, `join` | Search head only |

Put streaming commands before transforming ones, and avoid non-streaming commands
before a transforming one — doing so forces the entire dataset onto the search head
before it can be reduced.

A common accidental pattern:

```spl
index=web | sort - _time | stats count BY status
```

The `sort` is pointless (stats doesn't care about order) and forces every event to
the search head first. Remove it.

## Subsearch limits

Subsearches — `[ search ... ]` — are convenient and silently lossy. Defaults:

| Limit | Default | Effect when exceeded |
|---|---|---|
| `maxout` | 10 000 results | **Silently truncated** — no warning in most contexts |
| `maxtime` | 60 s | Subsearch is finalized with partial results |
| `ttl` | 300 s | Cached result reuse |

Silent truncation is the danger. A subsearch building an allow-list from 12 000
hosts returns 10 000, and the search reports findings for the missing 2 000 that
look like real results.

For `format`-style subsearches (the default), the output also has to fit in the
resulting boolean expression, which has its own length ceiling.

**Prefer these alternatives:**

```spl
# Instead of: index=a [search index=b | fields user]
index=a OR index=b
| stats values(index) AS idx BY user
| where mvcount(idx)=2
```

```spl
# Instead of a subsearch allow-list, use a lookup
index=web NOT [| inputlookup known_hosts | fields host]
# becomes
index=web
| lookup known_hosts host OUTPUT host AS matched
| where isnull(matched)
```

Lookups have no 10 000-row truncation and are far cheaper.

When a subsearch is genuinely the right tool, raise the ceiling explicitly and say
so: `| head 50000` inside it does not help — the limit is in `limits.conf`.

## transaction

`transaction` is expensive, memory-bound and non-streaming. It is occasionally
necessary — when grouping genuinely depends on event ordering, `startswith`/
`endswith`, or `maxpause` semantics that `stats` cannot express.

Everything else should be `stats`:

```spl
# Slow
... | transaction session_id | eval duration=duration

# Fast, and correct for the same intent
... | stats min(_time) AS start, max(_time) AS end, count, values(action) AS actions
      BY session_id
| eval duration = end - start
```

`transaction` also truncates: `maxopenevents` (default 100 000) and
`maxopentxn` (default 5 000) drop transactions once exceeded, again without a loud
error.

## Field filters that never reach the index

A search-time field filter in the base search is normally cheap: for
`status=404` Splunk also looks up the raw term `404` in the index, so only events
containing it are decompressed. That shortcut is lost when the field is a
**calculated field (`EVAL-`) or an alias (`FIELDALIAS-`)** in any props stanza that
can apply. Splunk then rewrites the filter as an OR of every way the field could be
produced — including `source="*"`-style clauses that match everything — and the
search reads every event of the index/sourcetype, filtering only after extraction.
No error, no warning: just a scan count equal to the event count of the whole
sourcetype.

The classic case is `log_level` on `index=_internal sourcetype=splunkd`: recent
versions define `EVAL-log_level` in `system/default/props.conf` for many
`[source::...]` stanzas, so `log_level=ERROR` does not filter at all. Measured on
one Splunk 10.4 instance, last hour, same 458 results:

```spl
index=_internal sourcetype=splunkd log_level=ERROR    ```comment("131,599 events scanned")```

index=_internal sourcetype=splunkd ERROR log_level=ERROR    ```comment("835 events scanned")```
```

On a 24 h dashboard panel the same change took a search from about 50 s to 3 s
(9.8 M to 21 k events scanned).

**Fix:** keep the field filter for exactness and add the value as a raw term (or
`TERM()`) in front of it — `(ERROR OR WARN) log_level IN (ERROR, WARN)`. This is
only correct when the value always appears as a whole token in `_raw`; if the
field is computed (upper-cased, mapped, coalesced from another field whose raw
spelling differs), a raw term can drop events. Compare result counts before and
after.

**How to detect it — do not assume, check:**

- The job's normalized search shows the rewrite:
  `| rest /services/search/jobs/<sid> | table normalizedSearch` (or Job Inspector
  → `normalizedSearch`). A `(field=value OR source=... OR source="*" ...)`
  expansion is the sign.
- `splunk btool props list --debug | grep -E "EVAL-<field>|FIELDALIAS-.*<field>"`
  shows which stanzas define it; this varies by version and installed apps.
- `scanCount` close to the total event count of the sourcetype while
  `eventCount` is small.

## TERM and segmentation

Splunk indexes raw text by breaking on major breakers (spaces, newlines) and minor
breakers (`. , : ; = - / \ [ ] ( )` and others). Values containing minor breakers —
IPs, GUIDs, file paths, email addresses — get split into multiple terms.

`TERM()` tells Splunk to look up the whole string as one term, skipping the
scan-and-filter step:

```spl
index=firewall TERM(192.168.1.50)
index=proxy TERM(a1b2c3d4-e5f6-7890-abcd-ef1234567890)
```

Caveats worth knowing before recommending it:

- The value must not contain major breakers (no spaces).
- It matches the *whole* term as segmented — `TERM(192.168.1)` won't match
  `192.168.1.50`.
- On indexes where the value spans breakers differently than expected, `TERM()`
  returns nothing. Verify with a small time range before deploying.

`CASE()` works similarly for case-sensitive matching.

## Memory limits that truncate silently

| Command | Limit | Default |
|---|---|---|
| `mvexpand` | `max_mem_usage_mb` | 500 MB, then **drops rows** |
| `stats` / `sistats` | `maxresultrows` | 50 000 for some modes |
| `sort` | `maxresultrows` | 100 000, truncates without error by default |
| `top` / `rare` | implicit `limit=10` | returns only 10 rows unless `limit=0` |
| `lookup` | `max_matches` | 1 000 per input row |

`sort` truncation is particularly easy to miss: `| sort - count` on 200 000 rows
keeps the top 100 000 only, which is fine, but `| sort user` on the same data
silently discards half. Use `| sort 0 - count` to disable the limit when you
genuinely need all rows — and think about whether you do.

`top` defaulting to 10 catches people constantly: `| top src_ip` is not "all source
IPs by frequency", it is the ten most frequent. Use `| top limit=0 src_ip` or
`| stats count BY src_ip | sort - count`.

## The rest command

`| rest` on object endpoints (`saved/searches`, `admin/macros`, `data/ui/views`,
`saved/eventtypes`, `data/transforms/lookups`) is often the slowest part of an
admin dashboard on a search head with thousands of objects (Enterprise Security
alone ships thousands of saved searches). splunkd builds every entry with every
attribute before the search sees it.

- **`count=0`** is needed to get all entries (default 30) — it is not an
  optimisation, it is correctness.
- **`f=<field>`** (repeatable, wildcards allowed: `f=eai:acl*`,
  `f=action.correlationsearch.*`) returns only the attributes listed. This cuts
  transfer and parsing, often by an order of magnitude on `saved/searches`. Check
  every field the rest of the search uses is listed: a missing one silently
  becomes null. A dotted subfield such as `f=eai:acl.app` may return nothing; use
  the wildcard `f=eai:acl*`.
- **`search="<attr>=<value>"`** filters server-side
  (`search="action.correlationsearch.enabled=1 OR is_scheduled=1"`). It returns
  fewer rows but splunkd still walks every object, so the gain is mostly transfer;
  keep a `| search` guard afterwards if exact matching matters.
- **`add_orphan_field=0`** on `saved/searches` skips the per-search orphan check.
- **One call, not several.** Two panels calling the same endpoint at once contend
  inside splunkd: on a loaded search head a 2 s call regularly became 20–30 s when
  several clients requested `saved/searches` at the same time. Fetch once with
  the union of filters and fields, tag rows, and split afterwards (a dashboard base
  search with post-process chains).
- If it is still too slow, it is a candidate for a scheduled search writing a
  lookup, accepting that the dashboard is then as fresh as the schedule.

## Per-event evals that belong after stats

`eval` is streaming, so it is easy to treat as free. Expensive functions
(`case()` with many `match()` regexes, `urldecode`, `replace`, `spath`) on
hundreds of thousands of events are not. When the eval only classifies a value
that is also a group-by key, aggregate on the raw value first, classify the few
distinct rows, then aggregate again:

```spl
index=_internal sourcetype=splunkd_access method=POST uri="/servicesNS/*"
| rex field=uri "^/servicesNS/[^/]+/(?<app>[^/]+)/(?<object>[^?]+)"
| stats count BY user, app, object    ```comment("classify distinct objects, not every event")```
| eval object_type = case(match(object, "^saved/searches"), "saved search",
                          match(object, "^data/ui/views"), "dashboard",
                          true(), mvindex(split(object, "/"), 0))
| stats sum(count) AS count BY user, app, object_type
```

The result is identical as long as the eval depends only on group-by fields.
`max`/`min`/`sum`/`count` re-aggregate cleanly; `dc()` and `avg()` do not — carry
`values()` or sum/count pairs instead. On 640 k events this kind of change gave
10–20 %: worth doing, but the event read usually dominates.

## Expensive wrapper macros

Product macros that "return the data" often do much more than the panel needs.
Enterprise Security's `notable` macro, for example, runs lookups, tagging and
severity/urgency logic on every finding before any filter. A panel that only
counts findings matching a condition can read the index directly (`index=notable`
plus the condition) and reproduce only the steps whose output it uses — on one
instance this took a panel from 4–5 s to 0.6 s.

Reproduce the semantics, not just the fields: `notable` keeps the latest event per
finding id before anything else, so a direct search must do the same or it will
count superseded copies. Fields that only exist after the macro's enrichment
cannot be filtered in the base search. Compare outputs on real data — including
the empty case and a case with a known match — before replacing the macro.

An eventtype used as a filter brings its own search string with it, including any
`_time>=`/`_time<=` or `earliest=`/`latest=` terms (ES suppression eventtypes have
these). Those can replace the dashboard's time range instead of intersecting it;
put explicit `earliest=`/`latest=` in the base search when that matters.

## Measuring instead of guessing

Don't reason about which part is slow — measure it.

```spl
# Job inspector data for recent searches
index=_audit action=search info=completed
| table _time, user, total_run_time, scan_count, event_count, search
| sort - total_run_time
```

For a single job, `| rest /services/search/jobs/<sid>` gives `runDuration`,
`scanCount`, `eventCount` and `normalizedSearch` (what the search was rewritten
into — see [field filters](#field-filters-that-never-reach-the-index)).

Key ratio: `scan_count` vs `event_count`. Scanning 40 million events to return
3 000 means the filtering is happening too late. That ratio, not wall-clock time,
tells you whether the search itself is the problem or the data volume is.

In the UI, the Job Inspector breaks down time per command — `command.search.index`
vs `command.stats` vs `command.join` immediately shows where the time went.

**When comparing a rewrite, measure fairly and prove equivalence:**

- Wall-clock time on a shared search head varies several-fold with load (the
  same search measured 3 s and 20 s minutes apart). Run old and new alternately,
  three or more times each, over the same fixed window (`earliest=-24h@h
  latest=@h`, not `now`), and compare medians. `scanCount` is stable under load
  and is the better before/after figure.
- Check that results are identical, not just similar: same row count and a hash
  of the sorted output (`| sort 0 ... | outputcsv` then `md5sum`), including an
  empty-result case and a case that does match.

