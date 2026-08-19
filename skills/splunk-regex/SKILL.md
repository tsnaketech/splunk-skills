---
name: splunk-regex
description: Write, debug and place regular expressions in Splunk — rex and regex in SPL, field extractions in props.conf and transforms.conf, SEDCMD, LINE_BREAKER, timestamp patterns. Use this skill whenever the user is extracting fields from raw events, parsing an unstructured or custom log format, writing or fixing a rex, asking why an extraction returns nothing or why events are split wrongly, or working with EXTRACT-, REPORT-, TRANSFORMS-, SEDCMD or LINE_BREAKER. Also use for French phrasings ("extraction de champs", "expression régulière Splunk", "parsing de logs"). Trigger even when the user only pastes a pattern and a sample event — reviewing an extraction is exactly what this skill is for.
---

# Splunk regex and field extraction

Two questions decide everything, and they must be answered in this order:

1. **Where does the extraction belong** — search time or index time?
2. **Does the pattern actually match the data**, on real events rather than an idea
   of what the events look like?

Getting the first wrong is expensive to undo. Getting the second wrong produces an
extraction that returns nothing, silently, with no error.

## Search time by default

| | Search time | Index time |
|---|---|---|
| Applied | when the search runs | when data is written |
| Fixable | yes — edit and rerun | **no** — already-indexed data keeps the old result |
| Cost | per search, per event scanned | once, at ingest, on the indexers |
| Visible to `tstats` | no | yes |
| Storage | none | increases index size |

**Default to search time.** A search-time extraction that turns out wrong is edited
and forgotten; an index-time mistake requires reindexing, which on production volumes
is often simply not going to happen.

Index time is justified in a small number of cases:

- The field is needed by `tstats` on raw events (see `splunk-spl`).
- The value is used as a filter on very high-volume searches, where the search-time
  extraction cost dominates.
- The field must exist for `WRITE_META`/`fields.conf` reasons — bucket-level filtering.

If someone asks for an index-time extraction, confirm they need it. In most cases they
want search-time and are reaching for index-time for performance reasons that a
correctly ordered search would solve anyway.

## Named capture is the only form to use

```
(?<fieldname>pattern)
```

Splunk accepts `(?P<name>...)` too, but `(?<name>...)` is the documented form and what
appears throughout the docs. Numbered groups (`\1`, `$1`) matter only inside
`transforms.conf` `FORMAT` — never rely on them for field naming in SPL.

Field names must be alphanumeric plus underscore. No spaces, no hyphens — a hyphen in
a capture name produces a field that later commands cannot reference cleanly.

## Never write a pattern against imagined data

The dominant failure mode is a regex written against what the log *probably* looks
like. It is syntactically valid, it matches nothing, and nothing errors.

Before writing a pattern, get a real event:

```spl
index=<index> sourcetype=<sourcetype> earliest=-1h
| head 5
| table _raw
```

After writing it, check the non-matches — not the matches:

```spl
index=<index> sourcetype=<sourcetype> earliest=-1h
| rex "your_pattern_here"
| where isnull(your_field)
| head 10
| table _raw
```

An extraction that works on 90% of events and silently drops the rest is the common
case, not the exception. Formats drift, optional segments appear, and the tail of the
distribution is where the interesting events usually are.

If the user has not shown a sample event, ask for one. Writing a pattern from a format
description is guessing, and it should be labelled as such if you do it anyway.

## Flavour and escaping

Splunk uses PCRE. Lookahead and lookbehind work, named capture works, `\d \w \s` work.
Two things differ from what people expect:

- **Escaping differs by context.** In SPL, the pattern lives in a double-quoted string,
  so a literal backslash is `\\`. In a `.conf` file it is a raw value — write `\d`, not
  `\\d`. Copying a working pattern from one to the other without adjusting is a
  frequent, hard-to-spot bug.
- **`^` on `_raw` may not be where you think.** For many sourcetypes `_raw` begins with
  the original timestamp, so `^` anchors before it, not before the message body.

## Reference files

- **`references/search-time.md`** — `rex`, `regex`, `match()`, `replace()`, sed mode,
  `max_match`, and `EXTRACT-` in `props.conf`. Read for anything that parses at search
  time.
- **`references/index-time.md`** — `props.conf`/`transforms.conf`, `TRANSFORMS-` vs
  `REPORT-` vs `EXTRACT-`, `SEDCMD`, `LINE_BREAKER`, event breaking, timestamp
  recognition. Read when parsing happens at ingest, or when writing a TA.
- **`references/performance.md`** — catastrophic backtracking, anchoring, why a bad
  `EXTRACT-` slows every search on a sourcetype, engine limits. Read when a search is
  slow or a regex times out.
- **`references/testing.md`** — building a test harness with `makeresults`, diagnosing
  "it matches nothing", `btool`, reloading extractions, validating index-time config
  safely. Read when debugging rather than writing.

## Related skills

- **`splunk-spl`** — SPL itself: `spath` and JSON, multivalue fields, null handling,
  and the commands surrounding an extraction.
- **`splunk-ucc-framework`** — where `props.conf` and `transforms.conf` live inside a
  TA built with UCC, and how they get packaged.

## Output format

Give the pattern in a fenced block, then a breakdown of the non-obvious parts, then
what happens to events that do not match. Always state which context the escaping is
written for — SPL or `.conf` — since the same pattern differs between the two.

For anything index-time, say explicitly that it applies only to newly indexed data.
Users routinely expect a `props.conf` change to fix yesterday's events.
