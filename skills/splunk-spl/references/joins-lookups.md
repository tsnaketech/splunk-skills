# Correlation, joins and lookups

## Contents

- [Why join is usually wrong](#why-join-is-usually-wrong)
- [Replacing join with stats](#replacing-join-with-stats)
- [Other correlation patterns](#other-correlation-patterns)
- [When join is actually justified](#when-join-is-actually-justified)
- [Lookups](#lookups)
- [Wildcard, CIDR and time-bounded lookups](#wildcard-cidr-and-time-bounded-lookups)
- [inputlookup and outputlookup](#inputlookup-and-outputlookup)

## Why join is usually wrong

`join` in SPL is not SQL `JOIN`. It runs the right-hand side as a subsearch, which
means it inherits every subsearch limit:

- **50 000 rows** from the subsearch (`subsearch_maxout` for join specifically),
  then silently truncated.
- **60 second** default timeout, after which partial results are used.
- Runs entirely on the search head, non-streaming.
- Default `type=inner`, so truncation silently *removes* rows from the final
  result — the output looks clean and is incomplete.

The failure mode is the problem: you get a plausible, smaller result set with no
indication that anything was dropped. In a detection, this means missed events.

## Replacing join with stats

The universal rewrite. Search both sides in one base search, then group by the key:

```spl
# Instead of:
index=auth
| join user [ search index=hr | fields user, department ]

# Do:
(index=auth) OR (index=hr)
| stats values(department) AS department,
        count(eval(index="auth")) AS auth_events
        BY user
| where auth_events > 0
```

The pattern generalizes:

| join type | stats equivalent |
|---|---|
| inner | `| where isnotnull(field_from_b) AND isnotnull(field_from_a)` |
| left (`type=left`) | no filter — left rows keep null on the right |
| "exists in both" | `| stats dc(index) AS n BY key | where n=2` |
| "in A but not B" | `| stats values(index) AS i BY key \| where i="a"` (single value) |

Use `eval` inside aggregations to tag origin cleanly:

```spl
(index=firewall action=allowed) OR (index=threatintel)
| eval src_type = if(index="threatintel", "intel", "traffic")
| stats values(threat_category) AS category,
        count(eval(src_type="traffic")) AS hits
        BY dest_ip
| where hits > 0 AND isnotnull(category)
```

This is one distributed search instead of two, with no truncation ceiling.

## Other correlation patterns

**Enrichment from a small static set** → lookup, not join. See below.

**Sequence detection** (A then B within N minutes) → `streamstats` or
`transaction`, not join:

```spl
(index=auth action=failure) OR (index=auth action=success)
| sort 0 _time
| streamstats time_window=5m count(eval(action="failure")) AS fails BY user
| where action="success" AND fails >= 5
```

**Comparing two time periods** → `timewrap`, or `eval` bucketing:

```spl
index=web earliest=-14d@d latest=@d
| eval period = if(_time >= relative_time(now(), "-7d@d"), "current", "previous")
| stats count BY period, status
```

**Set membership against a large list** → `lookup`, or `stats` with the OR pattern.

## When join is actually justified

Rare, but real:

- Both sides are small and already aggregated (a few hundred rows each).
- You need `type=outer` semantics on multiple fields that `stats` can't express
  cleanly.
- Readability genuinely matters more than performance in a one-off investigation.

If you use it, bound it and be explicit:

```spl
| join type=left max=0 user
    [ search index=hr earliest=-1d@d | dedup user | fields user, department ]
```

`max=0` removes the default limit of 1 matched row per key — the default silently
keeps only the first match, which is another quiet correctness bug.

## Lookups

A lookup is a search-time enrichment from a CSV or KV store collection. It is
streaming, distributed, and has no 50 000-row truncation. Prefer it over any
subsearch that fetches a reference list.

```spl
index=web
| lookup asset_inventory ip AS src_ip OUTPUT owner, criticality, business_unit
| where criticality="high"
```

Syntax points that trip people up:

- `lookup <name> <lookup_field> AS <event_field>` — the direction reads backwards
  from what most expect. The lookup's field comes first.
- `OUTPUT` overwrites existing fields; `OUTPUTNEW` only fills nulls. Using
  `OUTPUT` when the event already has that field silently replaces real data.
- Omitting `OUTPUT` returns every non-key column, which is usually more than you
  want.
- `local=true` forces the lookup to run on the search head — needed when the
  lookup file isn't distributed to indexers.
- Default `max_matches` is 1 000 per input row for CSV lookups; a non-unique key
  will multiply your rows.

**Non-matching rows are kept with null values.** To filter to matches only, add
`| where isnotnull(owner)`. To find non-matches (very common for "unknown asset"
detections), `| where isnull(owner)`.

## Wildcard, CIDR and time-bounded lookups

These require configuration in `transforms.conf`, not just SPL — worth knowing so
you don't promise behaviour the environment doesn't have.

- **Wildcard matching** needs `match_type = WILDCARD(field)` in the lookup
  definition. Without it, `*` in the CSV is a literal asterisk.
- **CIDR matching** needs `match_type = CIDR(subnet)`. Then a CSV row with
  `10.0.0.0/8` matches any address in that range.
- **Time-bounded lookups** (asset ownership changing over time) need
  `time_field` and `time_format` set, plus `max_offset_secs`.

If the user needs these and the lookup isn't configured for them, say so — the SPL
alone will not do it.

## inputlookup and outputlookup

`inputlookup` reads a lookup as a result set, without any events:

```spl
| inputlookup asset_inventory
| where criticality="high"
| stats count BY business_unit
```

`append=t` merges it into existing results — useful for comparing live data to a
reference:

```spl
index=asset_discovery earliest=-1d@d
| stats latest(_time) AS last_seen BY ip
| inputlookup append=t asset_inventory
| stats values(last_seen) AS last_seen, values(owner) AS owner BY ip
| where isnull(last_seen)      | # in inventory, never seen
```

`outputlookup` writes results back. Two behaviours to be deliberate about:

- **It overwrites the whole lookup by default.** `append=t` adds instead.
- **It runs at the end of the search**, on whatever rows reach it — including an
  empty result set, which will wipe the lookup. Guard state-tracking searches:

```spl
... 
| where count > 0
| outputlookup append=t createinapp=t tracking_state.csv
```

For anything updated frequently or read by many searches, use a KV store
collection rather than a CSV — CSV lookups are re-read and re-distributed on
change, which becomes a bundle-replication problem at size.
