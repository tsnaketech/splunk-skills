# Operational context — <CUSTOMER>

> Template. Populate from `COLLECT.md` sections 1, 7, 9. Delete this blockquote when filled.
> Last verified: `<YYYY-MM-DD>`

## Topology

| Role | Count | Notes |
|---|---|---|
| Search head | `<n>` | `<clustered? captain? URL>` |
| Indexer | `<n>` | `<clustered? RF/SF? sites?>` |
| Cluster manager | `<n>` | `<hostname pattern>` |
| Deployment server | `<n>` | `<how many clients>` |
| Heavy forwarder | `<n>` | `<what parses there>` |
| License manager | `<n>` | `<entitlement>` |

Which tier parses: `<indexers / heavy forwarders>` — determines where index-time config
must be deployed. See `splunk-ops/references/deployment.md`.

## Installed apps and TAs

| App | Version | Purpose | Notes |
|---|---|---|---|
| `<app>` | `<version>` | `<what it does>` | `<customizations, overrides>` |

Apps that override defaults — these explain otherwise surprising behaviour:

| App | Overrides | Why |
|---|---|---|
| `<app>` | `<what>` | `<reason>` |

## Change process

| | |
|---|---|
| Config changes | `<process, lead time, approver>` |
| Emergency changes | `<process>` |
| Maintenance window | `<when>` |
| Who can push bundles | `<who>` |
| Test environment | `<exists? representative?>` |

## Scheduling conventions

| | |
|---|---|
| Concurrency limit | `<computed max>` |
| Scheduled search share | `<max_searches_perc>` |
| Busiest minutes | `<from the cron distribution search>` |
| Convention for new searches | `<e.g. avoid minute 0-5, stagger by 7>` |

Searches currently being skipped — existing coverage gaps, worth knowing before adding
more load:

| Saved search | Skips/week | Reason |
|---|---|---|
| `<name>` | `<n>` | `<reason>` |

## Known issues

The section that becomes most valuable over time. Record anything that cost you time.

| Issue | Symptom | Cause | Workaround | Since |
|---|---|---|---|---|
| `<short name>` | `<what you see>` | `<why>` | `<what to do>` | `<date>` |

Recurring patterns worth expecting:

- `<e.g. sourcetype X drops out every Sunday 02:00-04:00 during source maintenance>`
- `<e.g. licence usage spikes on the 1st of each month — batch job, expected>`

## History

Events that explain current state. A platform's oddities usually have a reason, and
knowing it prevents "fixing" something deliberate.

| Date | What happened | Still relevant because |
|---|---|---|
| `<date>` | `<migration, upgrade, incident, onboarding>` | `<consequence today>` |
