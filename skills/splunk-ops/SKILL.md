---
name: splunk-ops
description: Administer and operate a Splunk Enterprise platform — deployment topology, indexes.conf and bucket lifecycle, retention and sizing, deployment server and cluster bundles, roles and authentication, capacity planning, licensing, upgrades and maintenance. Use this skill whenever the user is configuring, sizing, deploying or changing a Splunk platform, or asks about indexers, search heads, clustering, forwarders, indexes.conf, serverclass.conf, authorize.conf, retention, buckets, SmartStore, license usage, or upgrade procedures. Also use for French phrasings ("administration Splunk", "rétention des données", "dimensionnement", "cluster d'indexeurs"). Do NOT use for diagnosing a broken or degraded platform (see splunk-troubleshooting), for writing searches (see splunk-spl), or for add-on development (see splunk-ucc-framework).
---

# Splunk platform administration

Administration mistakes differ from search mistakes in one important way: **many are
not reversible**. A retention setting that rolls buckets to frozen deletes data that no
backup will bring back. A cluster bundle push overwrites what was on the members. An
index-time parsing change does nothing for the events already written.

So the governing rule of this skill is: **establish the current state before changing
it, and know which changes are one-way.**

## Before proposing any change

Three questions, every time:

1. **What is the current configuration, as merged?** Not what the user thinks it is —
   what `btool` reports. Another app almost always overrides something.
2. **Which tier does this change belong on**, and how does it get there? Deploying the
   right config to the wrong place is the most common administration error in Splunk.
3. **Is it reversible?** If not, say so before the procedure, not after.

When the answer to any of these is unknown, the first deliverable is the command that
finds out — not the change.

## Configuration precedence

Most "my setting is ignored" cases are precedence, not syntax.

For global context (index-time, indexes, inputs), highest wins:

```
$SPLUNK_HOME/etc/system/local/
$SPLUNK_HOME/etc/apps/<app>/local/     (apps in ASCII order by directory name)
$SPLUNK_HOME/etc/apps/<app>/default/
$SPLUNK_HOME/etc/system/default/       (never edit)
```

For app/user context (search-time extractions, saved searches, macros), user-level
overrides app-level, which overrides global.

Two rules that follow:

- **Never edit anything in `default/`** — not `system/default`, not an app's `default/`.
  Upgrades and bundle pushes overwrite them. Put changes in the matching `local/`.
- **App directory name determines precedence** between apps. An app named `zz_overrides`
  wins over `splunk_ta_foo`. This is used deliberately, and it also causes surprises.

Always verify with:

```bash
splunk btool <conf> list --debug
splunk btool inputs list monitor:///var/log --debug
splunk btool check
```

The `--debug` column shows which file each setting came from. This single command
answers more administration questions than any other.

## Where configuration goes, by tier

Getting this wrong is the classic error — and it fails silently, since the config is
valid, just in a place that never reads it.

| Target | Distribution mechanism | Location on the source |
|---|---|---|
| Universal/heavy forwarders | Deployment server | `etc/deployment-apps/` |
| Clustered indexers | Cluster manager bundle | `etc/manager-apps/` (9.x; `master-apps/` in 8.x) |
| Search head cluster members | Deployer | `etc/shcluster/apps/` |
| Standalone instance | Direct | `etc/apps/` |

Two consequences worth stating explicitly whenever they apply:

- **Index-time parsing (`props.conf`, `transforms.conf`) must reach the indexers**, or
  the heavy forwarder if one is in the path — not the universal forwarders. A UF does
  almost no parsing.
- **Never edit apps directly on a cluster member or SHC member.** The next bundle push
  overwrites them. Changes go to the manager/deployer and get pushed.

Applying bundles:

```bash
splunk apply cluster-bundle --answer-yes          # indexer cluster
splunk apply shcluster-bundle -target https://<member>:8089 -auth admin:<pw>
splunk reload deploy-server                        # deployment server
```

## Restart, reload, or neither

| Change | Action needed |
|---|---|
| Search-time extraction, saved search, macro | `| extract reload=t` or endpoint reload |
| `indexes.conf` new index | Restart (or cluster bundle push) |
| Index-time parsing (`TRANSFORMS-`, `LINE_BREAKER`, `SEDCMD`, timestamps) | Restart of the parsing tier |
| `inputs.conf` | Restart, or reload for some input types |
| `authorize.conf` roles | Reload via endpoint |
| `server.conf` cluster settings | Usually restart, sometimes rolling |

On an indexer cluster, prefer a **rolling restart** over restarting members
individually, and take a member out cleanly rather than killing it:

```bash
splunk offline                                    # graceful, avoids fixup storms
splunk enable maintenance-mode                    # on the manager, before planned work
splunk rolling-restart cluster-peers
splunk disable maintenance-mode
```

Maintenance mode suppresses bucket fixup activity during planned work. Forgetting to
disable it afterwards leaves the cluster without self-healing — a real and common
oversight.

## Version terminology

Splunk renamed cluster roles around 8.2–9.0: *master* became *manager*
(`master-apps/` → `manager-apps/`, `cluster-master` → `cluster-manager`). Both forms
work in many places for compatibility, but paths differ.

Ask for the version before giving a path-specific procedure, or give both and say which
applies where. Licensing and capacity guidance in particular has changed substantially
across recent versions — verify against the platform's actual version rather than
assuming.

## Reference files

- **`references/architecture.md`** — components and roles, distributed topologies,
  clustering (replication and search factor), when each topology is justified. Read
  when designing or documenting a deployment.
- **`references/indexes-buckets.md`** — `indexes.conf`, bucket lifecycle, retention,
  volumes, SmartStore. Read for anything about data storage or retention. **The
  irreversible settings live here.**
- **`references/deployment.md`** — deployment server and `serverclass.conf`, cluster
  bundles, SHC deployer, app precedence in practice. Read when distributing config.
- **`references/users-auth.md`** — roles, capabilities, index access control, LDAP and
  SAML. Read for access control and multi-tenancy questions.
- **`references/capacity-licensing.md`** — sizing indexers and search heads, search
  concurrency limits, license model and usage tracking. Read for sizing, cost, or
  "can this platform handle X".
- **`references/maintenance.md`** — upgrades, rolling operations, backup and restore,
  health monitoring. Read for planned change procedures.

## Related skills

- **`splunk-troubleshooting`** — diagnosing a platform that is broken or degraded.
- **`splunk-spl`** — the searches used to inspect a platform.
- **`splunk-regex`** — index-time parsing configuration that admins deploy.
- **`splunk-ucc-framework`** — add-ons that admins install and configure.

## Output format

For a procedure: numbered steps, with the verification command after each step that
changes state. Say what a successful result looks like — an admin following a procedure
needs to know whether step 3 worked before running step 4.

Flag irreversible steps in the step itself, not in a note at the end.

For configuration, give the complete stanza with the file it belongs in and the tier it
must be deployed to. A `.conf` snippet without those two pieces of context is a
guessing game.
