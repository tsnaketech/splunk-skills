# Filling this skill

Run these searches on the target platform, paste the results into the reference files,
and update the verification date in `SKILL.md`.

Most of it is automated by `scripts/collect_env.py` — run that first, then use the
searches below for what it cannot reach and for the judgement calls it cannot make.

Everything here is **read-only**. Nothing in this guide changes the platform.

## Contents

- [Before you start](#before-you-start)
- [1. Platform identity](#1-platform-identity)
- [2. Indexes](#2-indexes)
- [3. Sourcetypes and volume](#3-sourcetypes-and-volume)
- [4. Fields per sourcetype](#4-fields-per-sourcetype)
- [5. Knowledge objects](#5-knowledge-objects)
- [6. Data models and CIM](#6-data-models-and-cim)
- [7. Scheduled searches](#7-scheduled-searches)
- [8. Access and roles](#8-access-and-roles)
- [9. Known issues](#9-known-issues)
- [Sanitizing before saving](#sanitizing-before-saving)

## Before you start

You need at minimum the `search` capability and read access to the indexes being
inventoried. Several `| rest` searches need `rest_properties_get` or admin-level
capability; where a search returns nothing, that is usually why rather than an empty
platform.

Set a scratch time range of 30 days for the volume searches — shorter windows miss
weekly-cycle sources, longer ones are slow.

## 1. Platform identity

```spl
| rest /services/server/info
| table splunk_server, version, build, server_roles, os_name, numberOfCores, physicalMemoryMB
```

```spl
| rest /services/apps/local
| search disabled=0
| table title, label, version
| sort title
```

The apps list tells you which TAs are present, which premium apps are licensed, and
often what the platform is actually for. Note `Splunk_SA_CIM` (CIM in use),
`SplunkEnterpriseSecuritySuite` (ES), `SA-ITOA` (ITSI).

Total daily volume:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-30d@d
| eval gb = b/1024/1024/1024
| timechart span=1d sum(gb) AS daily_gb
```

→ `SKILL.md`, platform identity table.

## 2. Indexes

Configuration, including retention — this is the authoritative list:

```spl
| rest /services/data/indexes
| search disabled=0 title!=_*
| eval size_gb = round(currentDBSizeMB/1024, 1),
       max_gb = round(maxTotalDataSizeMB/1024, 1),
       retention_days = round(frozenTimePeriodInSecs/86400, 0)
| table title, size_gb, max_gb, retention_days, totalEventCount, maxTotalDataSizeMB
| sort - size_gb
```

Which are actually receiving data:

```spl
| tstats count, min(_time) AS oldest, max(_time) AS newest WHERE index=* BY index
| eval oldest = strftime(oldest, "%F"), newest = strftime(newest, "%F")
| sort - count
```

An index in the first list but not the second is defined and empty — worth noting, since
searching it returns nothing and that looks like a broken search.

→ `references/indexes-sourcetypes.md`

## 3. Sourcetypes and volume

The single most useful inventory search — fast, complete, no licence data needed:

```spl
| tstats count, min(_time) AS oldest, max(_time) AS newest WHERE index=* BY index, sourcetype
| eval oldest = strftime(oldest, "%F"), newest = strftime(newest, "%F")
| sort index, - count
```

With ingest volume, to see what the platform actually spends its licence on:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-30d@d
| eval gb = b/1024/1024/1024
| stats sum(gb) AS gb_30d BY idx, st
| eval gb_day = round(gb_30d/30, 2)
| sort - gb_30d
```

Hosts per sourcetype, to know the scale of each source:

```spl
| tstats dc(host) AS hosts, count WHERE index=* BY index, sourcetype
| sort - hosts
```

→ `references/indexes-sourcetypes.md`

## 4. Fields per sourcetype

Run per sourcetype that matters. This is the part that cannot be fully automated —
choosing which fields are worth recording is judgement.

```spl
index=<index> sourcetype=<sourcetype> earliest=-24h@h
| head 5000
| fieldsummary maxvals=5
| eval coverage_pct = round(count/5000*100, 1)
| table field, coverage_pct, distinct_count, values
| sort - coverage_pct
```

**Coverage is the number to record**, not just the field name. A field present on 12% of
events produces a `stats BY` that silently excludes most of the data — that is exactly
the kind of trap this skill exists to document.

A sample event is worth keeping for any sourcetype with custom parsing:

```spl
index=<index> sourcetype=<sourcetype> | head 1 | table _raw
```

Sanitize it (see below) before pasting.

Detecting multiple formats within one sourcetype:

```spl
index=<index> sourcetype=<sourcetype> earliest=-7d@d
| eval shape = case(
    match(_raw, "^\{"),                "json",
    match(_raw, "^<\d+>"),             "syslog_pri",
    match(_raw, "^\d{4}-\d{2}-\d{2}"), "iso_prefixed",
    true(),                            "other")
| timechart span=1d count BY shape
```

A shape appearing partway through the window means the format changed on that date —
a fact worth recording, because every extraction written before it is now partial.

→ `references/indexes-sourcetypes.md`

## 5. Knowledge objects

Macros — check here before writing logic that already exists:

```spl
| rest /servicesNS/-/-/admin/macros
| search eai:appName!=Splunk_SA_CIM eai:appName!=search
| table title, definition, args, eai:appName, eai:acl.sharing
| sort eai:appName, title
```

Lookup definitions:

```spl
| rest /servicesNS/-/-/data/transforms/lookups
| table title, filename, collection, external_type, match_type, eai:appName
| sort eai:appName, title
```

`match_type` matters — `WILDCARD` or `CIDR` lookups behave differently from exact
matching, and a search written assuming exact matching against a CIDR lookup gives
wrong results. See `splunk-regex` and `splunk-spl` for the mechanics.

Lookup contents, for small reference tables worth documenting:

```spl
| inputlookup <lookup_name>
| head 10
```

Field aliases and calculated fields — these explain why a field exists that is nowhere
in the raw data:

```spl
| rest /servicesNS/-/-/data/props/fieldaliases
| table title, value, eai:appName

| rest /servicesNS/-/-/data/props/calcfields
| table title, value, eai:appName
```

Event types and tags:

```spl
| rest /servicesNS/-/-/saved/eventtypes
| table title, search, tags, eai:appName

| rest /servicesNS/-/-/admin/tags
| table title, eai:appName
```

→ `references/knowledge-objects.md`

## 6. Data models and CIM

```spl
| rest /servicesNS/-/-/datamodel/model
| table title, eai:appName, acceleration
| sort title
```

The `acceleration` field is a JSON blob containing `enabled` and `earliest_time`. **The
acceleration window is critical** — a `tstats summariesonly=t` search beyond it returns
nothing with no error. Record the window per model.

Which models actually contain data:

```spl
| tstats summariesonly=t count FROM datamodel=Authentication WHERE earliest=-7d@d
| tstats summariesonly=t count FROM datamodel=Network_Traffic WHERE earliest=-7d@d
| tstats summariesonly=t count FROM datamodel=Web WHERE earliest=-7d@d
```

Run one per model of interest. A model that exists but returns zero is not populated —
either no data is CIM-mapped into it, or acceleration has not built. Both are worth
recording, because a search written against an empty model looks broken.

Which sourcetypes feed a model:

```spl
| tstats summariesonly=t count FROM datamodel=Authentication BY source, sourcetype
| rename "Authentication.*" AS "*"
```

→ `references/knowledge-objects.md`

## 7. Scheduled searches

```spl
| rest /services/saved/searches
| search is_scheduled=1
| table title, cron_schedule, dispatch.earliest_time, dispatch.latest_time,
        actions, eai:acl.app, eai:acl.owner, disabled
| sort eai:acl.app, title
```

Schedule distribution — reveals whether the platform has a contention problem before
anyone reports one:

```spl
| rest /services/saved/searches
| search is_scheduled=1
| rex field=cron_schedule "^(?<minute>\S+)"
| stats count BY minute
| sort - count
```

Searches that are failing or skipped, which is context worth having up front:

```spl
index=_internal sourcetype=scheduler status IN (skipped, deferred) earliest=-7d@d
| stats count BY savedsearch_name, reason
| sort - count
```

→ `references/operational-context.md`

## 8. Access and roles

What your own account can actually do:

```spl
| rest /services/authentication/current-context
| table username, roles, capabilities
```

Index access per role:

```spl
| rest /services/authorization/roles
| table title, srchIndexesAllowed, srchIndexesDefault, srchTimeWin, srchJobsQuota, imported_roles
| sort title
```

`srchIndexesDefault` is worth recording — it determines what a search without `index=`
actually covers, which is a frequent source of confusion.

→ `SKILL.md`, access section

## 9. Known issues

Not discoverable by a single search. Build this section over time — it is the part of
the skill that becomes genuinely valuable after a few months.

Starting points:

```spl
index=_internal sourcetype=splunkd (ERROR OR WARN) log_level IN (ERROR, WARN) earliest=-7d@d
| stats count, latest(_time) AS last BY component, host
| eval last = strftime(last, "%F %T")
| sort - count
| head 30
```

```spl
index=<index> earliest=-7d@d
| eval latency = _indextime - _time
| stats avg(latency) AS avg_s, p95(latency) AS p95_s BY sourcetype
| where avg_s > 300
| sort - avg_s
```

Record anything that surprised you, cost you time, or that you would have to rediscover.
"Sourcetype X drops out every Sunday during the source's maintenance window" is exactly
the kind of fact that is invisible in any inventory and saves an hour when it recurs.

→ `references/operational-context.md`

## Sanitizing before saving

**Decide what belongs in this file before pasting anything into it.** A skill file gets
copied, synced and shared more easily than you expect.

Remove or replace:

- Real hostnames and FQDNs → `<idx01>`, `<sh-prod>`, or a generic pattern
- IP addresses → keep the subnet structure if it matters, mask the host part
- Usernames, email addresses, account names
- Anything from a sample event that is personal data
- URLs containing tokens or session identifiers
- Customer names, if the engagement is confidential

Keep, because they are what makes the skill useful:

- Index and sourcetype names
- Field names and coverage percentages
- Macro and lookup names and definitions
- Naming conventions and their patterns
- Volumes, retention, acceleration windows

The dividing line: a field *name* is structure and belongs here; a field *value* from a
real event usually does not. When a sample event is genuinely needed to document a
format, rewrite it with fabricated values that preserve the shape.

If the platform is a customer's, confirm what you are allowed to keep after the
engagement ends before building this at all.
