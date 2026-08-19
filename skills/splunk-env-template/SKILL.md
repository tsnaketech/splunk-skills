---
name: splunk-env-template
description: "TEMPLATE — NOT YET FILLED IN. Rename to splunk-env-CUSTOMER and complete before use. Once filled, the description should read: Environment reference for the CUSTOMER Splunk platform — the real index names, sourcetypes, field names, macros, lookups, data models, naming conventions and known quirks of that specific platform. Use this skill for any task touching the CUSTOMER Splunk platform, so that searches and configuration use names that actually exist there rather than plausible guesses."
---

# Splunk environment: <CUSTOMER / PLATFORM NAME>

> **This file is a template.** Everything in angle brackets must be replaced.
> Read `COLLECT.md` for the searches that produce the content, then delete this
> blockquote and rename the skill directory to `splunk-env-<customer>`.

No model can guess an environment's index names, sourcetypes or field names. Without
this skill, searches are written against plausible-looking names and return nothing.
This skill exists to replace guessing with fact.

## Platform identity

| | |
|---|---|
| Customer / platform | `<name>` |
| Splunk version | `<x.y.z>` |
| Deployment type | `<standalone / distributed / indexer cluster / SHC>` |
| Search head URL | `<https://...>` |
| Daily ingest volume | `<N GB/day>` |
| CIM in use | `<yes — models X, Y / no / partial>` |
| Premium apps | `<Enterprise Security / ITSI / none>` |
| Inventory last verified | `<YYYY-MM-DD>` |

**Keep the verification date current.** An environment inventory that silently goes
stale is worse than none — it produces confident searches against indexes that were
renamed six months ago. Re-run `COLLECT.md` quarterly, or after any significant
onboarding.

## Rules for this environment

> Replace this section entirely. It is the highest-value part of the skill: the things
> that are true here and nowhere else, that would otherwise be discovered by getting
> them wrong.

Examples of what belongs here — delete and replace:

- Always scope searches to a named index. `index=*` is <blocked by role / very slow /
  covers N TB>.
- The main authentication data is in `<index>`, not where CIM would suggest.
- `<sourcetype>` has two log formats since `<date>`; extractions must handle both.
- Field `<x>` is populated on only `<N>%` of events in `<sourcetype>`.
- Do not use `summariesonly=t` beyond `<N>` days — acceleration window is `<N>` days.
- Timezone: `<sourcetype>` arrives in `<TZ>` and is not normalized.
- Scheduled searches must avoid minute 0 — see the platform's scheduling convention.

## Naming conventions

| Object | Convention | Example |
|---|---|---|
| Indexes | `<pattern>` | `<example>` |
| Sourcetypes | `<pattern>` | `<example>` |
| Apps | `<pattern>` | `<example>` |
| Saved searches | `<pattern>` | `<example>` |
| Macros | `<pattern>` | `<example>` |
| Lookups | `<pattern>` | `<example>` |
| Roles | `<pattern>` | `<example>` |

## Quick index map

The five to ten indexes that matter, for orientation. The full inventory is in
`references/indexes-sourcetypes.md`.

| Index | Contains | Retention | Volume/day | CIM model |
|---|---|---|---|---|
| `<index>` | `<what>` | `<N days>` | `<N GB>` | `<model or ->` |

## Access and constraints

| | |
|---|---|
| My role / capabilities | `<role name>` |
| Indexes I can search | `<list or "all">` |
| Can I edit config? | `<yes / no / via change request>` |
| Max search time range | `<srchTimeWin or "unlimited">` |
| Change process | `<ticket system, lead time, approver>` |
| Maintenance window | `<when>` |

This matters for the shape of an answer. If configuration changes require a two-week
change request, a reply that proposes editing `props.conf` is not actionable — the
useful answer is a search-time workaround plus the config change to submit.

## Contacts

| Role | Who | For |
|---|---|---|
| Platform owner | `<name>` | `<escalation, approvals>` |
| Indexer admin | `<name>` | `<infrastructure>` |
| Data owner: `<source>` | `<name>` | `<source-specific questions>` |

## Reference files

- **`references/indexes-sourcetypes.md`** — full index and sourcetype inventory with
  volumes, key fields, and coverage notes. Read whenever writing a search against data
  in this environment.
- **`references/knowledge-objects.md`** — macros, lookups, data models, event types,
  tags, field aliases. Read before writing something that already exists here.
- **`references/operational-context.md`** — topology, apps installed, known issues,
  historical quirks. Read for administration or troubleshooting tasks.

## Filling and maintaining this skill

`COLLECT.md` contains every search needed to populate the reference files, plus
`scripts/collect_env.py` which produces most of it automatically against the REST API.

## Related skills

The generic Splunk skills provide the technique; this one provides the facts. When both
apply, the facts here win — if a convention in this environment contradicts general
best practice, this file is authoritative and should say why.
