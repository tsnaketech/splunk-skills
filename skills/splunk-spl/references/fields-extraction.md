# Fields, extraction and null handling

## Contents

- [Discovering what fields exist](#discovering-what-fields-exist)
- [rex — see the splunk-regex skill](#rex--see-the-splunk-regex-skill)
- [spath and JSON](#spath-and-json)
- [Multivalue fields](#multivalue-fields)
- [Null handling](#null-handling)
- [eval typing traps](#eval-typing-traps)
- [search vs where](#search-vs-where)

## Discovering what fields exist

Before writing anything that names a field, confirm it. These are the tools:

```spl
# Full profile of every field in a sample
index=<index> sourcetype=<st> earliest=-1h | head 1000
| fieldsummary
| table field, count, distinct_count, mean, values

# What the extraction actually produced on one event
index=<index> sourcetype=<st> | head 1 | table *

# Which sourcetypes exist in an index, and how much
| metadata type=sourcetypes index=<index>
| eval last = strftime(lastTime, "%F %T")
| table sourcetype, totalCount, last

# Field coverage — is this field present on most events, or 2% of them?
index=<index> earliest=-24h@h
| eval has_field = if(isnull(myfield), "missing", "present")
| stats count BY has_field, sourcetype
```

That last one matters more than it looks. A field present on 3% of events makes a
`stats ... BY field` produce results that are technically correct and completely
unrepresentative.

## rex — see the splunk-regex skill

`rex` is covered in depth by the **`splunk-regex`** skill, along with `EXTRACT-`,
index-time extraction, and pattern performance. Read that skill for anything involving
writing or debugging a regular expression.

The one thing to carry into every search here: **a non-matching `rex` leaves the field
null, with no error**. Any later `where` or `stats BY` on that field then silently drops
those rows. Check coverage before trusting the numbers:

```spl
| rex "your_pattern"
| eval matched = if(isnull(your_field), "no", "yes")
| stats count BY matched
```

## spath and JSON

For JSON events, Splunk usually auto-extracts top-level fields. `spath` handles the
rest:

```spl
| spath input=payload path=user.details.email output=email
| spath path=events{}.type output=event_types
| spath path=items{0}.id output=first_id
```

Notation:

- `{}` — all elements of an array (produces a multivalue field)
- `{0}` — a specific index
- `.` — nesting

`spath` without arguments extracts everything, which on deeply nested JSON creates
hundreds of fields and is slow. Always specify `path` when you know what you want.

For JSON inside a field rather than `_raw`, `input=` is required — this is a frequent
omission.

`json_extract()` in `eval` is often cleaner for a single value:

```spl
| eval email = json_extract(payload, "user.details.email")
```

## Multivalue fields

Multivalue fields behave unlike scalars in ways that produce wrong counts.

```spl
| eval count_of  = mvcount(field)
| eval first     = mvindex(field, 0)
| eval last      = mvindex(field, -1)
| eval joined    = mvjoin(field, ", ")
| eval filtered  = mvfilter(match(field, "^admin"))
| eval deduped   = mvdedup(field)
| makemv delim="," field
| mvexpand field
| nomv field
```

Traps:

- **`stats count BY mv_field` counts the whole multivalue set as one group**, not
  once per value. Use `mvexpand` first if you want per-value counts — but see the
  memory limit below.
- **`mvexpand` has a 500 MB default limit** (`max_mem_usage_mb`) and **drops rows
  silently** past it. On high-cardinality data this loses data with no warning.
- **`=` comparison against a multivalue field** matches if *any* value matches,
  which is usually but not always what's wanted. Use `mvfind` or `mvfilter` when
  you need precision.
- `values()` in `stats` produces a multivalue field, sorted and deduplicated;
  `list()` preserves order and duplicates but caps at 100 values.

## Null handling

Null is the quietest source of wrong results in SPL.

```spl
| where isnull(field)
| where isnotnull(field)
| fillnull value="unknown" field
| eval x = coalesce(field_a, field_b, "default")
```

Key behaviours:

- **`eval` propagates null.** `| eval total = a + b` is null if either is null —
  the row survives but the value is gone. `coalesce(a,0) + coalesce(b,0)` is
  usually what was meant.
- **`stats` ignores nulls in aggregations** but `count` counts rows, so
  `count` and `count(field)` differ: the latter counts only non-null values. This
  distinction silently changes averages.
- **`BY` a field that is null drops the row entirely** from `stats` output. If a
  category is missing from your results, this is usually why — `fillnull` before
  the `stats`.
- **`!=` does not match nulls.** `| where status != "200"` excludes events where
  `status` is null. To include them: `| where status != "200" OR isnull(status)`.
  This one causes missed detections regularly.

## eval typing traps

SPL is loosely typed and conversions are implicit, which hides errors.

```spl
| eval n = tonumber(str_field)         
| eval s = tostring(num_field)         
| eval s = tostring(bytes, "commas")   
| eval d = tostring(dur, "duration")   
```

- **String comparison vs numeric**: `"9" > "10"` is true as strings. Any field
  coming from `rex` or `strftime` is a string until converted. Use `tonumber()`
  before numeric comparison.
- **`tonumber` returns null on failure**, which then propagates — check for it when
  parsing untrusted values.
- **`round()` returns a number, `tostring(x, "commas")` returns a string** — sorting
  on the formatted version sorts lexically.
- **Case sensitivity**: field *names* are case-sensitive; the base search on raw text
  is case-insensitive; `eval`/`where` string comparison **is** case-sensitive. So
  `index=x status=ERROR` matches `error`, but `| where status="ERROR"` does not.
  This inconsistency is a frequent source of "it worked in the base search but not
  after the pipe". Normalize with `lower()` when comparing.

## search vs where

Both filter, and they are not interchangeable.

| | `search` | `where` |
|---|---|---|
| Wildcards | `status=4*` works | needs `like(status, "4%")` |
| Field-to-field | not supported | `where a=b` |
| Functions | no | yes — `isnull()`, `match()`, `cidrmatch()` |
| Case (strings) | insensitive | sensitive |
| Booleans | `AND OR NOT` | `AND OR NOT` plus operators |

`| search a=b` compares field `a` to the literal string `"b"`, never to field `b`.
This is a genuinely common bug — it produces zero results and looks correct.

Useful `where` functions:

```spl
| where cidrmatch("10.0.0.0/8", src_ip)
| where match(user, "^svc_")
| where like(path, "/admin/%")
| where in(status, "500", "502", "503")
| where NOT in(user, "root", "admin")
```

`cidrmatch` is the right way to do subnet filtering — string prefix matching on IPs
(`src_ip="10.*"`) is both slower and wrong at boundaries.
