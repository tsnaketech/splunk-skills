# Knowledge objects — <CUSTOMER>

> Template. Populate from `COLLECT.md` sections 5–6. Delete this blockquote when filled.
> Last verified: `<YYYY-MM-DD>`

Check this file before writing logic — reusing an existing macro or lookup keeps the
definition in one place, and matching the platform's own conventions matters more than
personal preference.

## Macros

| Macro | Args | Definition | App | Use for |
|---|---|---|---|---|
| `<name>` | `<n>` | `<definition>` | `<app>` | `<when to use it>` |

Call syntax reminder: `` `macro_name` `` with no args, `` `macro_name(arg1,arg2)` `` with.

## Lookups

| Lookup | Type | Key field(s) | Returns | Match type | Refreshed |
|---|---|---|---|---|---|
| `<name>` | `<csv / kvstore>` | `<field>` | `<fields>` | `<exact / WILDCARD / CIDR>` | `<how, how often>` |

**`match_type` changes behaviour.** A `CIDR` or `WILDCARD` lookup does not behave like an
exact-match one, and a search assuming exact matching against it returns wrong results
rather than no results.

Lookups that are stale or unmaintained:

- `<name>` — last updated `<date>`, `<consequence of relying on it>`

## Field aliases and calculated fields

These explain fields that exist in searches but appear nowhere in the raw data.

| Field | Source field | Sourcetype/app | Purpose |
|---|---|---|---|
| `<alias>` | `<original>` | `<where defined>` | `<CIM compliance / convenience>` |

## Event types and tags

| Event type | Definition | Tags | Use for |
|---|---|---|---|
| `<name>` | `<search>` | `<tags>` | `<what it identifies>` |

## Data models

| Model | Accelerated | Window | Populated by | Notes |
|---|---|---|---|---|
| `<Model>` | `<yes/no>` | `<N days>` | `<sourcetypes>` | `<gaps in coverage>` |

**The acceleration window is the number to get right.** A `tstats summariesonly=t`
search beyond it returns nothing, with no error — see
`splunk-spl/references/tstats-datamodels.md`.

Models that exist but are empty:

- `<Model>` — `<no CIM-mapped data / acceleration disabled>`

## CIM compliance state

| CIM model | Coverage here | Caveats |
|---|---|---|
| `<Model>` | `<full / partial / none>` | `<which sourcetypes are mapped, which are not>` |

Where the environment deviates from CIM — record these, because they are the cases where
a standard CIM search silently misses data:

- `<sourcetype>` uses `<field>` where CIM expects `<cim_field>`, and no alias exists.

## Reusable saved searches

Searches worth building on rather than rewriting.

| Saved search | App | What it produces | Schedule |
|---|---|---|---|
| `<name>` | `<app>` | `<output>` | `<cron or ad hoc>` |
