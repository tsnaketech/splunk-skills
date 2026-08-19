# Search-time extraction

## Contents

- [rex](#rex)
- [Sed mode](#sed-mode)
- [The regex command](#the-regex-command)
- [match and replace in eval](#match-and-replace-in-eval)
- [EXTRACT- in props.conf](#extract--in-propsconf)
- [Choosing between rex and EXTRACT-](#choosing-between-rex-and-extract-)
- [Common patterns](#common-patterns)

## rex

```spl
| rex field=_raw "user=(?<username>[^\s,]+)"
| rex field=path "/(?<app>[^/]+)/(?<resource>[^/?]+)"
| rex max_match=0 "ip=(?<all_ips>\d{1,3}(?:\.\d{1,3}){3})"
| rex offset_field=match_pos "error=(?<err>\w+)"
```

Behaviour that matters:

- **`field=_raw` is the default.** Pass `field=` explicitly when parsing an
  already-extracted value — a surprising number of "it doesn't work" cases are a `rex`
  run against `_raw` when the data is in another field.
- **Non-matching events keep the field null**, with no error and no warning. The event
  survives; the field just isn't there. Any later `where` or `stats BY` on that field
  then quietly drops it.
- **`max_match=0`** captures every occurrence into a multivalue field. Default is 1 —
  first match only. `max_match=3` caps at three.
- **Multiple named groups** in one pattern extract in a single pass, which is cheaper
  than several `rex` commands over the same text.
- **`rex` does not overwrite an existing field by default** when the match fails; the
  prior value stays. On a successful match it does overwrite.

Chaining alternatives for heterogeneous formats:

```spl
| rex "format_a_pattern (?<user>\S+)"
| rex "format_b_pattern user:(?<user>\S+)"
```

The second `rex` only fills in where the first failed, since a failed match leaves the
field untouched. This is a clean way to handle a sourcetype with two log formats — but
verify the ordering: if both patterns can match the same event, the last one wins.

## Sed mode

Rewrites a field's value rather than extracting from it:

```spl
| rex field=email mode=sed "s/@.*/@REDACTED/"
| rex field=_raw mode=sed "s/password=\S+/password=****/g"
| rex field=path mode=sed "s/\/\d+\//\/ID\//g"
```

- `s/find/replace/flags` — `g` for global, `i` for case-insensitive.
- `y/abc/xyz/` for character transliteration.
- Operates on the field in place. To keep the original, copy it first with `eval`.

Sed mode is the right tool for masking sensitive values in search output. It is *not*
a security control — the raw data is still in the index, and anyone able to run a
search can read it. For real redaction, mask at index time with `SEDCMD` (see
`references/index-time.md`), which is destructive and therefore actually effective.

## The regex command

Filters events rather than extracting. It keeps events whose field matches:

```spl
| regex _raw="error|fatal|critical"
| regex src_ip!="^10\."
| regex user="^svc_"
```

Use it when the base search can't express the condition. It is more expensive than a
base-search filter, so put every filter you can before the first pipe first — see
`splunk-spl/references/performance.md`.

For simple containment, `where like()` or a base-search wildcard is usually clearer and
faster than `regex`.

## match and replace in eval

```spl
| eval is_internal = if(match(src_ip, "^(10|192\.168)\."), "yes", "no")
| eval clean = replace(path, "/\d+/", "/ID/")
| eval domain = replace(email, "^.*@", "")
```

- `match(field, "pattern")` returns a boolean — useful inside `if`, `case`, `where`.
- `replace(field, "pattern", "replacement")` returns a new value; `\1` refers to a
  capture group in the replacement.
- Both take the pattern as an SPL string, so backslashes need doubling in some
  contexts. When a pattern behaves differently in `eval` than in `rex`, escaping is the
  first thing to check.

`match()` is the right way to express a regex condition in `where`; `rex` extracts, it
does not filter.

## EXTRACT- in props.conf

A search-time extraction defined once for a sourcetype, applied automatically to every
search:

```ini
# props.conf
[my:sourcetype]
EXTRACT-user_and_action = user=(?<username>[^\s,]+)\s+action=(?<action>\w+)
EXTRACT-status = \bstatus[=:]\s*(?<status_code>\d{3})\b
```

Points to get right:

- **The name after `EXTRACT-` is arbitrary** but must be unique within the stanza. Use
  something descriptive — it appears in `btool` output and in troubleshooting.
- **No `\\` escaping.** The `.conf` value is raw: write `\d`, `\s`, `\.`.
- **It applies to `_raw` by default.** To source from another field:
  `EXTRACT-x = pattern in field2` — the `in <field>` suffix goes at the end.
- **It runs on every search touching that sourcetype.** A slow pattern here taxes
  everyone, not just its author. See `references/performance.md`.
- **Changes need a reload**, not a restart: `| extract reload=t` in a search, or
  the debug refresh endpoint. New searches then pick it up.

`EXTRACT-` is the right home for an extraction that more than one person or dashboard
needs. A `rex` copy-pasted into fifteen saved searches is a maintenance problem waiting
to happen — the sixteenth will differ subtly.

## Choosing between rex and EXTRACT-

| Situation | Use |
|---|---|
| One-off investigation | `rex` |
| Pattern still being iterated on | `rex` |
| Field needed by several searches or dashboards | `EXTRACT-` |
| Shipping a TA for a sourcetype | `EXTRACT-` (or `REPORT-`) |
| Field needed for CIM compliance | `EXTRACT-` plus field aliases |
| Extraction depends on search-specific logic | `rex` |

Prototype with `rex`, promote to `EXTRACT-` once the pattern is stable and proven
against the non-matching tail.

## Common patterns

Written for `.conf` context — in SPL, double the backslashes.

```
# IPv4 (loose — does not validate octet range)
(?<ip>\d{1,3}(?:\.\d{1,3}){3})

# key=value, unquoted or quoted
(?<key>\w+)=(?:"(?<qval>[^"]*)"|(?<val>[^\s,]+))

# ISO 8601 timestamp
(?<ts>\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)

# Email
(?<email>[^\s<>@]+@[^\s<>@]+\.[a-zA-Z]{2,})

# Windows path
(?<path>[A-Za-z]:\\(?:[^\\/:*?"<>|\r\n]+\\)*[^\\/:*?"<>|\r\n]*)

# UUID
(?<uuid>[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12})

# Bracketed severity
^\[(?<severity>DEBUG|INFO|WARN|ERROR|FATAL)\]

# Quoted string value, handling escaped quotes
(?<msg>"(?:[^"\\]|\\.)*")
```

Two habits worth keeping from these: use a negated character class (`[^\s,]+`) rather
than a lazy wildcard (`.*?`) whenever the delimiter is known, and anchor the pattern
when the field's position in the line is fixed. Both are correctness improvements as
much as performance ones — a lazy wildcard will happily match across a field boundary
when the expected delimiter is missing.
