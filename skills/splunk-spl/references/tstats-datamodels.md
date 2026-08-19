# tstats, data models and CIM

`tstats` is the single largest performance lever in Splunk — and the command whose
misuse most often produces an empty result set with no error message.

## Contents

- [What tstats can actually see](#what-tstats-can-actually-see)
- [Syntax that must be exact](#syntax-that-must-be-exact)
- [summariesonly and the acceleration gap](#summariesonly-and-the-acceleration-gap)
- [prestats and chaining](#prestats-and-chaining)
- [CIM field naming](#cim-field-naming)
- [CIM data model reference](#cim-data-model-reference)
- [Debugging an empty tstats](#debugging-an-empty-tstats)

## What tstats can actually see

`tstats` reads *indexed* data only. It cannot see search-time extracted fields.
This is the root cause of most empty results.

It can operate on:

1. **Indexed fields on raw events** — by default only `index`, `sourcetype`,
   `source`, `host`, `_time`, plus anything explicitly indexed via
   `fields.conf` / `INDEXED_EXTRACTIONS`.
2. **Accelerated data models** — via `FROM datamodel=<Name>`.
3. **tsidx namespaces** built by `tscollect`.

If the field is extracted at search time (the normal case for most fields), it is
invisible to `tstats` on raw events. Use `stats` instead, or accelerate a data
model that contains the field.

## Syntax that must be exact

```spl
| tstats summariesonly=t count
    FROM datamodel=Authentication
    WHERE nodename=Authentication.Failed_Authentication
      AND Authentication.app=win:remote
      earliest=-24h@h latest=@h
    BY Authentication.user, Authentication.src, _time span=1h
```

Rules that break the search when violated:

- **`tstats` is the first command.** It generates results; it cannot follow a pipe
  from a search. `index=x | tstats ...` is invalid.
- **`WHERE` comes before `BY`.** Reversing them is a syntax error.
- **Field names are fully qualified** with the dataset path when using a data
  model: `Authentication.user`, never `user`.
- **Time modifiers go inside `WHERE`**, not before the pipe.
- **`count` needs no field**; other aggregations need the qualified field:
  `dc(Authentication.src)`.
- **Wildcards in `WHERE` values are expensive** on accelerated models and
  sometimes silently unsupported on the summary — prefer exact matches, filter the
  rest after the `tstats`.

Field names lose the prefix in output only if you use `| rename` or the
`prestats`/`datamodel` pairing. By default, output columns keep the full path —
`| rename "Authentication.user" AS user` is almost always needed before further
processing.

## summariesonly and the acceleration gap

| Setting | Behaviour |
|---|---|
| `summariesonly=f` (default) | Reads summary where available, falls back to raw data for the rest. Complete but potentially very slow. |
| `summariesonly=t` | Reads only the accelerated summary. Fast, but **silently excludes data outside the acceleration window and any not-yet-built buckets**. |
| `allow_old_summaries=t` | Includes summaries built under a previous version of the data model definition. Without it, a recently edited model can return almost nothing. |

The trap: a detection written with `summariesonly=t` and a 7-day acceleration
window will silently return nothing when someone asks for 30 days. It won't error
— it will report "no results", which reads as "no threat".

For detections, `summariesonly=t` is normally correct (speed matters, and the
window matches the schedule). For investigations and back-testing, use
`summariesonly=f` or raw `stats`, and say why.

Check what's actually accelerated before relying on it:

```spl
| datamodel <Name> search
| head 1

| rest /servicesNS/-/-/datamodel/model
| search eai:acl.app=Splunk_SA_CIM
| table title, acceleration, acceleration.earliest_time
```

## prestats and chaining

`tstats` output cannot be fed directly to `timechart` or `chart` — the aggregation
is already done. Use `prestats=t`, which emits partial aggregates the downstream
command can finish:

```spl
| tstats prestats=t count FROM datamodel=Web WHERE earliest=-7d@d BY _time span=1h
| timechart span=1h count
```

Both sides must agree on the aggregation and the span. A mismatch produces numbers
that look plausible and are wrong.

To append multiple `tstats` into one timeline, use `prestats=t` with `append=t` on
subsequent calls:

```spl
| tstats prestats=t count FROM datamodel=Web BY _time span=1h
| tstats prestats=t append=t count FROM datamodel=Network_Traffic BY _time span=1h
| timechart span=1h count
```

## CIM field naming

CIM normalizes field names across sources. Using CIM names on non-CIM data (or
raw names inside a data model) is a frequent source of empty results.

Inside a data model, always `<Dataset>.<field>`. After a `tstats`, rename before
doing anything else:

```spl
| tstats summariesonly=t count FROM datamodel=Network_Traffic
    BY All_Traffic.src, All_Traffic.dest, All_Traffic.dest_port
| rename "All_Traffic.*" AS "*"
| stats sum(count) AS total BY src, dest, dest_port
```

The `| rename "Prefix.*" AS "*"` idiom is worth memorizing — it is the standard way
to flatten data model output.

## CIM data model reference

Common models and their root dataset, for building `FROM datamodel=` clauses:

| Model | Root dataset | Typical use |
|---|---|---|
| `Authentication` | `Authentication` | logins, failures, privileged auth |
| `Network_Traffic` | `All_Traffic` | firewall, flow |
| `Web` | `Web` | proxy, web server |
| `Endpoint` | `Processes`, `Filesystem`, `Registry`, `Services`, `Ports` | EDR, sysmon |
| `Change` | `All_Changes` | account/config changes, audit |
| `Malware` | `Malware_Attacks`, `Malware_Operations` | AV/EDR detections |
| `Intrusion_Detection` | `IDS_Attacks` | IDS/IPS |
| `Email` | `All_Email` | mail gateway |
| `Vulnerabilities` | `Vulnerabilities` | scanners |
| `Network_Sessions` | `All_Sessions` | DHCP, VPN sessions |
| `Data_Access` | `Data_Access` | file/data access auditing |

Note `Endpoint` has multiple root datasets — `FROM datamodel=Endpoint.Processes`,
not `FROM datamodel=Endpoint`.

Confirm the model exists and is populated before building on it. A CIM model with
no compliant data returns zero results just as convincingly as a well-written
search finding nothing.

## Debugging an empty tstats

Work down this list — the cause is almost always one of these, in order of
frequency:

1. **Field isn't indexed** — you're using a search-time field on raw events. Test
   with `stats` instead; if that works, the field isn't indexed.
2. **`summariesonly=t` outside the acceleration window** — set it to `f` and
   compare.
3. **Model edited recently** — add `allow_old_summaries=t`.
4. **Wrong dataset path** — `Authentication.user` vs `Authentication.Failed_Authentication.user`.
   Check with `| datamodel Authentication search | head 1`.
5. **Acceleration disabled or still building** — check the acceleration status in
   Settings → Data models, or via the REST call above.
6. **Data isn't CIM-compliant** — the model exists but the sourcetype was never
   mapped into it.

A fast bisection: run the same logic as `| datamodel <Name> <Dataset> search | stats ...`.
If that returns data and `tstats` doesn't, the problem is acceleration, not the
search.
