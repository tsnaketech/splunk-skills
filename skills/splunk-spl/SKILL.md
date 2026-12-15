---
name: splunk-spl
description: Write, review, debug and optimize Splunk SPL searches. Use this skill whenever the user is working with SPL, Splunk searches, saved searches, correlation/detection rules, dashboard panels, data models, tstats, CIM, or asks anything phrased as "search Splunk for...", "why is this search slow", "why does this return nothing", or pastes SPL to fix. Also use for SPL written in French ("recherche Splunk", "requête SPL"). Trigger even when the user only pastes a query with no explicit question — reviewing SPL is exactly what this skill is for. Do NOT use for Splunk add-on/TA development (see splunk-ucc-framework) or Splunk app frontends (see splunk-ui).
---

# Splunk SPL

SPL is easy to write and hard to write *correctly*. A search that is syntactically
valid can silently return nothing, return wrong numbers, or take twenty minutes on a
large index. The failure is usually invisible: no error, just a bad answer.

This skill exists to prevent the three failure modes that matter:

1. **Invented fields** — the single most common and most damaging error.
2. **Wrong-by-construction searches** — valid syntax, incorrect semantics.
3. **Searches that work on a demo index and collapse in production.**

## The rule that matters most: never invent a field name

A model writing SPL has a strong pull toward plausible field names — `user`,
`src_ip`, `status_code`, `EventCode`. Some exist in the target environment. Some
don't. The search returns zero results and the reason is not obvious.

**Do not name a field unless one of these is true:**

- It appears in data the user has shown you (sample events, previous output, a
  schema, a lookup definition).
- It is a CIM field and the search is scoped to a data model that defines it.
- It is one of the always-present internal fields: `_time`, `_raw`, `index`,
  `sourcetype`, `source`, `host`, `_indextime`, `splunk_server`, `linecount`.

When you don't know the schema, say so and give the user a discovery search
instead of guessing:

```spl
index=<index> sourcetype=<sourcetype> earliest=-1h
| head 1000
| fieldsummary
| table field, count, distinct_count, values
```

Flag guesses explicitly in your answer: "I've assumed the field is `src_ip` —
confirm with `| fieldsummary` before running this in production." A flagged
assumption is useful; a silent one wastes an hour of the user's time.

If a `splunk-env-*` skill or an environment inventory is available in context,
read it first and use the real index, sourcetype and field names from it.

## Ask before writing, when it changes the answer

Two things change the shape of a correct search, and guessing wrong makes it
useless:

- **Splunk version** — `tstats` behaviour, data model acceleration and a few
  commands differ between 8.x and 9.x.
- **Whether the data is CIM-normalized and accelerated** — this decides between
  `tstats` and raw `stats`, and changes every field name.

If the user hasn't said and the search is non-trivial, ask once, briefly. If they
want you to just produce something, state the assumption at the top of your answer
rather than burying it.

## Writing order (this is also the performance order)

SPL filters left to right, and everything after the first `|` runs on the search
head unless the command is streaming. The order below is not style — it is what
makes a search fast.

1. **`index=` always.** A search without `index=` hits every index the user can
   read. Never omit it.
2. **Then `sourcetype=` / `host=` / `source=`** — these are indexed fields, so
   filtering on them happens before events are decompressed.
3. **Then raw-text terms**, ideally `TERM()` for values containing minor breakers
   (IPs, GUIDs, paths) so Splunk uses the index rather than scanning. A filter on a
   calculated field or alias (`log_level` in `_internal` is one) never reaches the
   index — add the value as a raw term too; see `references/performance.md`.
4. **Then time** — always bound it. `earliest=-24h@h latest=@h` snaps to the hour
   and lets Splunk reuse cache across runs; `-24h` unsnapped does not.
5. **Then `fields`** — dropping unused fields early cuts the volume moved to the
   search head, often the biggest single win.
6. **Then transforming commands** (`stats`, `chart`, `timechart`).
7. **Cosmetics last** (`rename`, `sort`, `eval` for display, `table`).

The two habits with the largest effect: bound the time range, and put every filter
you can into the base search rather than a later `| search`.

## Choosing the right command

| Situation | Use | Not |
|---|---|---|
| Correlating two result sets on a key | `stats` by the key | `join` |
| Grouping events into sessions | `stats` / `streamstats` | `transaction` |
| Latest value per entity | `stats latest(x) by y` | `dedup` |
| Counting over an accelerated data model | `tstats` | `stats` on raw |
| Comparing two fields to each other | `where a=b` | `search a=b` |
| Filtering after a `stats` | `where` | `search` |

`join` and `transaction` are the two commands that most often turn a working
search into a broken or slow one. Details and rewrites in
`references/joins-lookups.md` and `references/performance.md`.

## Don't import syntax from other query languages

SPL is not KQL, not SQL, not Lucene. Constructs that look right and are not:

- `summarize count() by field` → SPL is `stats count by field`
- `project a, b` → SPL is `table a, b` or `fields a, b`
- `SELECT ... WHERE` → there is no `select`; filtering happens in the base search
- `ago(1d)` → SPL is `earliest=-1d`
- `field != null` → SPL is `where isnotnull(field)`
- `contains` → SPL is `like(field, "%x%")`, `match()`, or a wildcard in the base search

If a construct feels borrowed, check it before shipping it.

## Reference files

Read the relevant file when the task touches its area — each covers a place where
correct-looking SPL is commonly wrong.

- **`references/tstats-datamodels.md`** — `tstats`, accelerated data models, CIM
  field naming, `summariesonly`, `prestats`. Read this whenever the task mentions
  a data model, CIM, `tstats`, or "make this faster at scale".
- **`references/performance.md`** — why a search is slow, subsearch limits,
  `transaction`, `mvexpand` memory, map/reduce behaviour, `TERM()`, field filters
  that scan everything, slow `| rest` calls, expensive wrapper macros, and how to
  measure a rewrite and prove it returns the same results. Read when debugging
  slowness or writing anything that will run on high-volume indexes.
- **`references/joins-lookups.md`** — replacing `join`, lookup syntax and
  gotchas, `inputlookup`/`outputlookup`, wildcard and CIDR matching. Read for any
  enrichment or correlation task.
- **`references/time.md`** — time modifiers, snapping, `_time` vs `_indextime`,
  `timechart` vs `bin`, timezone traps, latency-tolerant scheduling. Read for
  scheduled searches, trending, or any "counts look wrong" problem.
- **`references/fields-extraction.md`** — `spath` and JSON, multivalue fields, null
  handling, `eval` typing traps, `search` vs `where`, field discovery. Read when
  debugging a field that is empty or behaves oddly.

For writing or debugging a regular expression itself — `rex` patterns, `EXTRACT-`,
index-time extraction, backtracking — use the **`splunk-regex`** skill instead.
- **`references/detection.md`** — correlation searches, tuning, throttling,
  risk-based alerting, and the specific traps in scheduled detections. Read for
  any alert, detection rule, or notable event work.

## Reviewing SPL the user pastes

When given an existing search, work through it in this order and report what you
find rather than immediately rewriting:

1. **Correctness** — does it answer the stated question? Look for `join` on a
   non-unique key, `dedup` where order isn't guaranteed, silent null propagation
   in `eval`, `NOT` inverting more than intended.
2. **Field validity** — flag any field you cannot confirm exists.
3. **Time** — bounded? snapped? does the window match the schedule?
4. **Performance** — filters pushed left? `fields` early? subsearch under limits?
5. **Then** offer a rewrite, explaining what changed and why.

Silently rewriting hides the bug from the user, and they'll reintroduce it next
time. Name the problem first.

## Output format

For a new search: a fenced ```spl block, then a short explanation of the non-obvious
parts, then any assumptions you made about fields or schema.

Comment complex searches inline — SPL supports it and it survives into the saved
search:

```spl
index=proxy sourcetype=proxy:access earliest=-24h@h
```comment("Exclude known-good automated traffic")```
| search NOT user IN ("svc_scan", "svc_backup")
| stats count, dc(dest) AS unique_dests BY src_ip
| where unique_dests > 50
```

Keep line breaks at pipes. A single-line 400-character search is unreviewable, and
review is where the errors get caught.
