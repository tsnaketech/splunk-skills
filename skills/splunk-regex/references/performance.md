# Regex performance in Splunk

A regex runs once per event. At a million events, a pattern that is a hundred
microseconds slower costs a minute and a half of search time. At index time it costs
throughput on every indexer, permanently.

## Contents

- [Catastrophic backtracking](#catastrophic-backtracking)
- [The three habits that matter](#the-three-habits-that-matter)
- [Filter before you extract](#filter-before-you-extract)
- [Why a bad EXTRACT- is worse than a bad rex](#why-a-bad-extract--is-worse-than-a-bad-rex)
- [Engine limits](#engine-limits)
- [Measuring](#measuring)

## Catastrophic backtracking

Nested quantifiers over overlapping character classes cause exponential blowup on
non-matching input. The match succeeds fast; the *failure* is what hangs.

```
# Dangerous — (a+)+ style nesting
(\w+\s*)+$
(\d+)*
([^,]*,)*x
```

On an event that nearly matches but fails at the end, the engine explores an
exponential number of ways to divide the input. A 40-character line can take minutes.

The fix is to remove the ambiguity — make each position matchable in exactly one way:

```
# Instead of ([^,]*,)*x  →  anchor and use a possessive-style negated class
[^x]*x

# Instead of (\w+\s*)+$  →  express the intent directly
[\w\s]+$
```

Symptom in Splunk: a search that runs fine on a small time range and hangs on a larger
one, with one CPU pinned. That is backtracking, not data volume.

## The three habits that matter

**1. Anchor when the position is known.**

```
# Scans the whole line looking for a match anywhere
user=(?<u>\S+)

# Starts at the beginning, fails fast on non-matching events
^\S+ \S+ user=(?<u>\S+)
```

Anchoring matters most for the events that *don't* match — an unanchored pattern tries
every starting offset before giving up.

**2. Prefer a negated character class over a lazy wildcard.**

```
# Lazy — the engine advances one character at a time, re-testing
"(?<msg>.*?)"

# Negated class — consumes in one pass
"(?<msg>[^"]*)"
```

This is also a correctness improvement: `.*?` will cross a delimiter if the expected
one is missing, silently capturing far more than intended. `[^"]*` cannot.

**3. Never start with `.*`.**

```
.*user=(?<u>\S+)      # forces a full scan plus backtracking
user=(?<u>\S+)        # same result, a fraction of the cost
```

A leading `.*` adds nothing — the regex engine already searches from every position
unless anchored. It only adds backtracking.

Two smaller ones worth applying: put the most likely branch first in an alternation
(`(ERROR|WARN|INFO)` if errors dominate the data), and use a non-capturing group
`(?:...)` when you don't need the capture, since captured groups cost memory per match.

## Filter before you extract

The cheapest regex is the one that never runs. Push filtering into the base search so
`rex` only sees candidate events:

```spl
# rex runs on every event in the index
index=web
| rex "user=(?<u>\S+)"
| where isnotnull(u)

# rex runs only on events that contain the literal string
index=web "user="
| rex "user=(?<u>\S+)"
```

The base-search term uses the index; the `rex` then processes a fraction of the events.
On large indexes this routinely changes runtime by an order of magnitude.

Same logic with `TERM()` for values containing minor breakers — see
`splunk-spl/references/performance.md`.

Also drop unneeded fields before a `rex` on anything other than `_raw`, and put `rex`
after the base search filters but before any transforming command, so it still runs
distributed on the indexers rather than on the search head.

## Why a bad EXTRACT- is worse than a bad rex

A `rex` costs only the search that contains it. An `EXTRACT-` in `props.conf` runs on
**every search that touches that sourcetype**, including other people's dashboards and
scheduled detections that nobody is watching.

Before promoting a pattern to `EXTRACT-`:

- Benchmark it on a realistic volume, including non-matching events.
- Anchor it if at all possible.
- Consider whether the field is needed often enough to justify the standing cost. A
  field used by one dashboard once a day does not belong in `props.conf`.

The same applies with more force to index-time `TRANSFORMS-`, which taxes ingestion
throughput on every indexer, permanently, for all data of that sourcetype.

## Engine limits

Splunk caps regex work rather than hanging forever. From `limits.conf`:

| Setting | Default | Effect |
|---|---|---|
| `depth_limit` (`[rex]`) | 1000 | Recursion depth; exceeded → the match fails |
| `match_limit` (`[rex]`) | 100000 | Backtracking steps; exceeded → the match fails |

The important part: **hitting a limit makes the match fail, not error loudly**. The
field comes back null and the search looks like it simply found nothing. If an
extraction works on some events and mysteriously not on longer ones, suspect
`match_limit` before suspecting the pattern.

Raising these limits is the wrong fix in nearly every case — it converts a fast failure
into a slow one. Rewrite the pattern.

`TRUNCATE` (default 10000 bytes, in `props.conf`) is a related trap: a pattern that
targets something past the truncation point can never match, because the text was
discarded at index time.

## Measuring

The Job Inspector breaks time down per command. `command.rex` sitting near the top of
the list is the signal.

Across saved searches:

```spl
index=_audit action=search info=completed
| table _time, user, total_run_time, scan_count, event_count, search
| search search="*rex*"
| sort - total_run_time
```

A useful A/B: run the same search twice, once with the base-search filter and once
without, and compare `scan_count` against `event_count` in each. A large gap means the
regex is doing work on events that a filter should have excluded.

For pattern-level comparison, build a fixed event set with `makeresults` and time each
variant — see `references/testing.md`.
