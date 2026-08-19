# Indexes and sourcetypes — <CUSTOMER>

> Template. Populate from `COLLECT.md` sections 2–4. Delete this blockquote when filled.
> Last verified: `<YYYY-MM-DD>`

## Index inventory

| Index | Purpose | Retention | Size | Volume/day | Notes |
|---|---|---|---|---|---|
| `<index>` | `<what it holds>` | `<N days>` | `<N GB>` | `<N GB>` | `<quirks>` |

Indexes that exist but are empty (searching them returns nothing — not a broken search):

- `<index>` — `<why: decommissioned / not yet onboarded / test>`

## Default index scope

Searches without `index=` cover: `<srchIndexesDefault for the working role>`

## Sourcetypes

One row per sourcetype that anyone actually searches. Skip the long tail.

| Index | Sourcetype | Source | Hosts | Volume/day | CIM model | Notes |
|---|---|---|---|---|---|---|
| `<index>` | `<sourcetype>` | `<what generates it>` | `<N>` | `<N GB>` | `<model or ->` | `<quirks>` |

## Field reference

One block per sourcetype that matters. Coverage is the percentage of events carrying the
field — record it, because a low-coverage field silently drops rows from any `stats BY`.

### `<sourcetype>`

Format: `<json / key=value / csv / custom>`
Timestamp: `<parsed from where, timezone, known offset>`
Extraction: `<automatic / EXTRACT- in app X / search-time only>`

| Field | Coverage | Example | Notes |
|---|---|---|---|
| `<field>` | `<N%>` | `<sanitized example>` | `<CIM alias, gotchas>` |

Sample event (sanitized — values fabricated, shape real):

```
<paste here>
```

Known format variations:

- `<date>`: `<what changed>` — extractions written before this handle only `<variant>`

## Sourcetypes with multiple formats

| Sourcetype | Variants | Since | Impact |
|---|---|---|---|
| `<sourcetype>` | `<A / B>` | `<date>` | `<which extractions are partial>` |

## Data freshness

Typical ingestion latency per sourcetype. Matters for scheduled search windows — see
`splunk-spl/references/detection.md` for aligning a schedule to measured latency.

| Sourcetype | Avg latency | p95 | Notes |
|---|---|---|---|
| `<sourcetype>` | `<N s>` | `<N s>` | `<batch collection, API polling interval>` |
