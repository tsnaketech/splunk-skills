# Testing and debugging extractions

## Contents

- [A test harness with makeresults](#a-test-harness-with-makeresults)
- [The diagnostic sequence for "it matches nothing"](#the-diagnostic-sequence-for-it-matches-nothing)
- [Finding the events that don't match](#finding-the-events-that-dont-match)
- [Debugging props.conf and transforms.conf](#debugging-propsconf-and-transformsconf)
- [Reloading without a restart](#reloading-without-a-restart)
- [Testing index-time changes safely](#testing-index-time-changes-safely)
- [erex and the field extractor](#erex-and-the-field-extractor)

## A test harness with makeresults

Iterate on a pattern against known input, without touching real data:

```spl
| makeresults
| eval _raw="2024-01-15T10:23:45Z host=web01 user=jdoe action=login status=200"
| rex "user=(?<username>[^\s]+)\s+action=(?<action>\w+)"
| table _raw, username, action
```

Several test cases at once, including the ones that should fail:

```spl
| makeresults
| eval tests = split("2024-01-15 user=jdoe action=login;;2024-01-15 user=\"j doe\" action=login;;2024-01-15 action=login;;malformed line no fields", ";;")
| mvexpand tests
| rename tests AS _raw
| rex "user=(?<username>[^\s]+)"
| eval matched = if(isnull(username), "NO MATCH", "matched")
| table matched, username, _raw
```

This is the shape worth reaching for whenever a pattern is non-trivial. Deliberately
include the awkward cases — a quoted value with a space, a missing field, a truncated
line — because those are what the pattern will meet in production and what a
hand-checked "it works" misses.

To compare two candidate patterns on the same input, run both and diff the columns:

```spl
| makeresults
| eval _raw="..."
| rex "(?<v1>pattern_a)"
| rex "(?<v2>pattern_b)"
| eval same = if(v1==v2, "identical", "DIFFERENT")
| table same, v1, v2
```

## The diagnostic sequence for "it matches nothing"

Work down this list. The cause is nearly always in the first three.

**1. Is the pattern reading the right field?**

```spl
... | rex field=message "pattern"     # not _raw
```
`rex` defaults to `_raw`. If the data is in an extracted field, the default silently
matches nothing.

**2. Does `_raw` look like you think it does?**

```spl
index=x sourcetype=y | head 1 | table _raw
```
Check for a leading timestamp (which breaks `^` anchoring), unexpected quoting, tabs
rendered as spaces in the UI, or the value being in a nested JSON string rather than
flat text.

**3. Is the escaping right for the context?**

SPL strings need `\\d`; `.conf` files need `\d`. A pattern copied between the two
without adjustment is the classic silent failure.

**4. Is case sensitivity biting?**

Regex in Splunk is case-sensitive by default, unlike the base search. Add `(?i)` at the
start of the pattern if needed.

**5. Is the event truncated?**

`TRUNCATE` defaults to 10000 bytes at index time. If the target text sits past that
point, it was never indexed. Check with `| eval len=len(_raw) | stats max(len)`.

**6. Are you hitting `match_limit`?**

A pattern that works on short events and fails on long ones is backtracking into the
limit — the match fails silently. See `references/performance.md`.

Simplify to bisect: strip the pattern down to its first capture group and confirm that
matches, then add the rest back one piece at a time. The failure is almost always in a
specific segment, and this finds it in a couple of minutes.

## Finding the events that don't match

The check that matters most, and the one most often skipped:

```spl
index=<index> sourcetype=<sourcetype> earliest=-24h@h
| rex "your_pattern"
| eval matched = if(isnull(your_field), "no", "yes")
| stats count BY matched
```

If coverage is under 100%, look at what failed:

```spl
index=<index> sourcetype=<sourcetype> earliest=-24h@h
| rex "your_pattern"
| where isnull(your_field)
| head 20
| table _raw
```

Twenty raw events usually make the missing variant obvious — an optional field, a
second log format, a quoted value, an empty string where a value was assumed.

For a sourcetype with genuinely mixed formats, quantify the split before writing
anything:

```spl
index=<index> sourcetype=<sourcetype> earliest=-1h
| eval shape = case(
    match(_raw, "^\{"),                    "json",
    match(_raw, "^\d{4}-\d{2}-\d{2}"),     "iso_prefixed",
    match(_raw, "^<\d+>"),                 "syslog_pri",
    true(),                                "other")
| stats count BY shape
```

## Debugging props.conf and transforms.conf

**What configuration is actually in effect** — merged across all apps, with the file
each setting came from:

```bash
splunk btool props list my:sourcetype --debug
splunk btool transforms list --debug | grep -A5 my_transform
splunk btool fields list --debug
```

`btool` is the authoritative answer to "why is my setting being ignored". Usually
another app defines the same stanza and wins on precedence.

**Check for config errors before restarting:**

```bash
splunk btool check
splunk cmd btool props list --debug 2>&1 | grep -i invalid
```

**Where the parsing happens** — confirm the TA is deployed to the right tier. Index-time
config must be on indexers or heavy forwarders, not universal forwarders. See
`references/index-time.md`.

## Reloading without a restart

Search-time extractions reload dynamically:

```spl
| extract reload=t
```

Or via the REST endpoint:

```bash
curl -k -u admin:pass https://localhost:8089/services/admin/conf-props/_reload
curl -k -u admin:pass https://localhost:8089/servicesNS/-/-/admin/transforms-extract/_reload
```

Index-time changes (`TRANSFORMS-`, `SEDCMD`, `LINE_BREAKER`, timestamp settings) require
a restart of the parsing instance. There is no reload path for these — they run in the
ingestion pipeline.

## Testing index-time changes safely

Index-time mistakes are permanent for the data already written, so validate before
deploying:

**1. Test the pattern at search time first.** Any `TRANSFORMS-` regex can be checked as
a `rex` against real events. If it doesn't work there, it won't work at ingest.

**2. Use a scratch index and a oneshot:**

```bash
splunk add oneshot /path/to/sample.log -index test_parsing -sourcetype my:sourcetype
```

Then inspect the result — event count, boundaries, `_time`, extracted fields:

```spl
index=test_parsing
| eval line_count = len(_raw) - len(replace(_raw, "\n", ""))
| table _time, line_count, _raw
```

Wrong event counts point at `LINE_BREAKER`; wrong `_time` points at the timestamp
settings.

**3. Clean between attempts:**

```bash
splunk clean eventdata -index test_parsing
```

**4. For `nullQueue` routing, dry-run as a search first.** Count what the regex would
discard before it starts discarding it:

```spl
index=<index> earliest=-24h@h
| eval dropped = if(match(_raw, "your_drop_regex"), "would_drop", "keep")
| stats count BY dropped, sourcetype
```

A drop pattern that is slightly too broad is invisible once deployed — the events
simply never arrive, and nobody notices until someone goes looking for them.

## erex and the field extractor

`erex` generates a pattern from examples:

```spl
index=x
| erex username examples="jdoe,asmith,bwilliams"
| table username
```

It prints the generated regex in the job messages. Treat it as a starting point, never
as the final artefact — the patterns it produces are usually over-general and rarely
anchored.

The interactive Field Extractor (IFX) in the Splunk UI does the same thing with a GUI
and writes an `EXTRACT-` into `props.conf` for you. Same caveat: read what it generated
and tighten it before shipping, particularly if it is going into a TA.
