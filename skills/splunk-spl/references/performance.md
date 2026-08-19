# SPL performance

Most slow searches are slow for one of five reasons. Check them in this order — the
first two account for the majority.

## Contents

- [The five causes](#the-five-causes)
- [Streaming vs non-streaming](#streaming-vs-non-streaming)
- [Subsearch limits](#subsearch-limits)
- [transaction](#transaction)
- [TERM and segmentation](#term-and-segmentation)
- [Memory limits that truncate silently](#memory-limits-that-truncate-silently)
- [Measuring instead of guessing](#measuring-instead-of-guessing)

## The five causes

1. **Unbounded or unsnapped time range.** `earliest=-24h` recomputes on every run
   and never hits cache; `earliest=-24h@h` does. An unbounded search reads all
   time. This is the cheapest fix and the most commonly missed.
2. **Filtering after the first pipe.** `index=x | search status=404` reads and
   decompresses every event, then discards most. `index=x status=404` filters at
   the indexer. Move every filter you can into the base search.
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

## Measuring instead of guessing

Don't reason about which part is slow — measure it.

```spl
# Job inspector data for recent searches
index=_audit action=search info=completed
| table _time, user, total_run_time, scan_count, event_count, search
| sort - total_run_time
```

Key ratio: `scan_count` vs `event_count`. Scanning 40 million events to return
3 000 means the filtering is happening too late. That ratio, not wall-clock time,
tells you whether the search itself is the problem or the data volume is.

In the UI, the Job Inspector breaks down time per command — `command.search.index`
vs `command.stats` vs `command.join` immediately shows where the time went.
