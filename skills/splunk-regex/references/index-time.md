# Index-time parsing

Everything here applies **only to data indexed after the change**. Already-indexed
events keep whatever parsing was in effect when they were written. Say this explicitly
whenever proposing an index-time change — users routinely expect it to fix yesterday's
data.

## Contents

- [Which stanza does what](#which-stanza-does-what)
- [Event breaking and LINE_BREAKER](#event-breaking-and-line_breaker)
- [Timestamp recognition](#timestamp-recognition)
- [SEDCMD](#sedcmd)
- [transforms.conf and indexed fields](#transformsconf-and-indexed-fields)
- [Routing and filtering](#routing-and-filtering)
- [Where these files live in a TA](#where-these-files-live-in-a-ta)
- [Deployment order](#deployment-order)

## Which stanza does what

Three `props.conf` prefixes are easy to confuse:

| Prefix | When | Points to | Purpose |
|---|---|---|---|
| `EXTRACT-` | search time | inline regex | Simple field extraction |
| `REPORT-` | search time | `transforms.conf` stanza | Extraction needing `FORMAT`, delimiters, or reuse |
| `TRANSFORMS-` | **index time** | `transforms.conf` stanza | Indexed fields, routing, masking, sourcetype override |

`REPORT-` and `TRANSFORMS-` both reference `transforms.conf`, which is why they get
mixed up. The difference is *when*: `REPORT-` is search time and reversible,
`TRANSFORMS-` is index time and not.

Use `REPORT-` over `EXTRACT-` when you need multi-value extraction, dynamic field
names via `FORMAT`, delimiter-based extraction (`DELIMS`), or the same transform reused
by several sourcetypes.

## Event breaking and LINE_BREAKER

The single most counter-intuitive setting in Splunk parsing.

```ini
[my:sourcetype]
SHOULD_LINEMERGE = false
LINE_BREAKER = ([\r\n]+)(?=\d{4}-\d{2}-\d{2})
TRUNCATE = 10000
```

**The text captured by group 1 is discarded, and the break happens there.** Group 1 is
not a delimiter that stays with either event — it is removed. This is why
`LINE_BREAKER` patterns almost always capture the newline(s) in group 1 and use a
lookahead for the thing that starts the next event.

Rules:

- **A capture group is mandatory.** Without one, `LINE_BREAKER` does nothing useful.
- **Always set `SHOULD_LINEMERGE = false`** when using `LINE_BREAKER`. Leaving the
  default `true` runs the slower line-merging logic and can undo the breaking.
- **`LINE_BREAKER` runs before everything else** — before timestamp extraction, before
  transforms. Get it right first; nothing downstream can compensate for badly split
  events.
- **`TRUNCATE`** defaults to 10000 bytes and silently cuts longer events. Raise it for
  multi-line stack traces or large JSON payloads.

The legacy alternative, for line-merging mode:

```ini
SHOULD_LINEMERGE = true
BREAK_ONLY_BEFORE = ^\d{4}-\d{2}-\d{2}
MAX_EVENTS = 500
```

Prefer `LINE_BREAKER` with `SHOULD_LINEMERGE = false` — it is substantially faster and
easier to reason about. The merge path exists mainly for legacy configurations.

Symptom to recognize: events that each contain several logical records, or a stack
trace split into one event per line. Both are `LINE_BREAKER` problems, not extraction
problems — and a `rex` will not fix them.

## Timestamp recognition

```ini
[my:sourcetype]
TIME_PREFIX = ^\[
TIME_FORMAT = %Y-%m-%dT%H:%M:%S.%3N%z
MAX_TIMESTAMP_LOOKAHEAD = 32
TZ = UTC
```

- **`TIME_PREFIX` is a regex** matching what comes *before* the timestamp. Parsing
  starts at the end of that match.
- **`TIME_FORMAT` is strptime, not a regex.** Mixing the two up is common.
- **`MAX_TIMESTAMP_LOOKAHEAD`** caps how far past the prefix Splunk looks. Too small
  and the timestamp is missed; too large wastes cycles on every event.
- **Set `TZ` explicitly** when the raw event has no timezone. Otherwise the indexer's
  timezone applies, which shifts `_time` by whole hours — see
  `splunk-spl/references/time.md` for how that manifests in searches.

Getting this wrong writes bad `_time` values permanently. If timestamps look shifted or
events cluster at index time, this is where to look. Setting all three of
`TIME_PREFIX`, `TIME_FORMAT` and `MAX_TIMESTAMP_LOOKAHEAD` also measurably speeds up
ingestion, because Splunk stops guessing.

## SEDCMD

Rewrites raw text at index time, before it is written:

```ini
[my:sourcetype]
SEDCMD-mask_ccn = s/\b(?:\d[ -]*?){13,16}\b/CREDITCARD-MASKED/g
SEDCMD-mask_pwd = s/password=\S+/password=REDACTED/g
SEDCMD-strip_ansi = s/\x1b\[[0-9;]*m//g
```

- Multiple `SEDCMD-` entries apply in lexicographic order of their names. When ordering
  matters, name them `SEDCMD-01_x`, `SEDCMD-02_y`.
- **This is destructive.** The original text is never written to the index and cannot
  be recovered. That is the point for redaction, and the danger for everything else.
- Test on a scratch index first — a wrong `SEDCMD` on production data is unrecoverable.

`SEDCMD` is the correct tool for stripping secrets before they land in the index.
Search-time `rex mode=sed` only hides them from output.

## transforms.conf and indexed fields

Creating a genuinely indexed field takes three files:

```ini
# transforms.conf
[extract_customer_id]
REGEX = customer_id=(\w+)
FORMAT = customer_id::$1
WRITE_META = true
```

```ini
# props.conf
[my:sourcetype]
TRANSFORMS-custid = extract_customer_id
```

```ini
# fields.conf
[customer_id]
INDEXED = true
```

All three are required. Missing `fields.conf` is the usual reason a supposedly indexed
field is invisible to `tstats`.

Dynamic field names from the data itself:

```ini
[extract_kv_pairs]
REGEX = (\w+)=([^\s,]+)
FORMAT = $1::$2
MV_ADD = true
```

`FORMAT = $1::$2` means "use capture 1 as the field name, capture 2 as the value".
`MV_ADD = true` appends rather than overwriting when the pattern matches repeatedly.

Before adding an indexed field, be sure it is needed. Indexed fields grow the tsidx
files, slow ingestion, and cannot be removed retroactively. A search-time extraction
plus a well-ordered search solves most of what people reach for indexed fields to fix.

## Routing and filtering

Same machinery, different `DEST_KEY`:

```ini
# Drop noisy events entirely
[drop_healthchecks]
REGEX = GET /health HTTP
DEST_KEY = queue
FORMAT = nullQueue

# Route to a different index
[route_to_security]
REGEX = (?i)authentication\s+fail
DEST_KEY = _MetaData:Index
FORMAT = security

# Override sourcetype based on content
[override_sourcetype]
REGEX = ^<\d+>.*CISCO
DEST_KEY = MetaData:Sourcetype
FORMAT = sourcetype::cisco:asa
```

Common `DEST_KEY` values: `queue` (with `FORMAT = nullQueue` to discard),
`_MetaData:Index`, `MetaData:Sourcetype`, `MetaData:Host`, `_raw`.

Note the inconsistent underscore — `_MetaData:Index` but `MetaData:Sourcetype`. This
trips people up regularly and produces a transform that silently does nothing.

Ordering in `props.conf` matters:

```ini
[my:sourcetype]
TRANSFORMS-01_drop = drop_healthchecks
TRANSFORMS-02_route = route_to_security
```

They run in lexicographic order of the suffix, so number them.

Filtering to `nullQueue` is the single most effective way to cut licence consumption,
but it is irreversible — dropped events are gone. Verify the `REGEX` against real data
before deploying, and consider routing to a short-retention index first as a dry run.

## Where these files live in a TA

In a UCC-built add-on (see `splunk-ucc-framework`):

```
package/
├── default/
│   ├── props.conf
│   ├── transforms.conf
│   └── fields.conf
└── README/
    └── props.conf.spec        (only for custom settings)
```

`ucc-gen build` copies these into `output/<ta_name>/default/`. Files in `default/` are
merged with what UCC generates — they are not overwritten wholesale, but keep custom
stanzas out of the ones UCC manages.

Never edit anything under `output/` — it is regenerated on every build.

## Deployment order

Index-time parsing runs on the first full Splunk instance the data passes through:

- **Universal forwarder** → parsing happens on the indexer (or an intermediate heavy
  forwarder). The UF does almost nothing beyond `LINE_BREAKER` in some configurations.
- **Heavy forwarder** → parsing happens there, and the indexer does not redo it.
- **HTTP Event Collector** → parsing happens on the receiving indexer.

So `props.conf` and `transforms.conf` must be deployed to **indexers**, or to heavy
forwarders when one is in the path — not to universal forwarders. Deploying the TA only
to the UF and wondering why nothing parses is one of the most common misconfigurations
in Splunk.

Restart or reload after deploying: index-time changes need a restart of the parsing
instance, unlike search-time extractions which reload dynamically.
