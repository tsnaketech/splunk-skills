# Maintenance and change procedures

## Contents

- [Before any planned change](#before-any-planned-change)
- [Upgrades](#upgrades)
- [Rolling restarts](#rolling-restarts)
- [Backup](#backup)
- [Restore and thawing](#restore-and-thawing)
- [Health monitoring](#health-monitoring)
- [Routine hygiene](#routine-hygiene)

## Before any planned change

A short checklist that prevents most bad evenings:

1. **Capture current state** — `btool` output for the configs being changed, `splunk
   show cluster-status`, current version on each tier.
2. **Back up `$SPLUNK_HOME/etc`** on the instances being changed. It is small and it is
   the only copy of the configuration.
3. **Know the rollback.** For a config change, the previous file. For an upgrade, the
   previous binary plus the pre-upgrade `etc` backup. If there is no rollback, say so
   explicitly before starting.
4. **Confirm the maintenance window covers the slow step** — bundle pushes and rolling
   restarts on a large cluster take longer than people expect.

## Upgrades

**Read the release notes and the version-specific upgrade path before planning.**
Splunk restricts which versions can upgrade directly to which; a multi-version jump
sometimes requires an intermediate stop. This changes between releases, so verify it for
the specific source and target versions rather than relying on a remembered rule.

The general ordering principle: **management tiers before the tiers that depend on
them**, and forwarders last. A workable sequence for a distributed deployment:

1. License manager
2. Cluster manager
3. Search head cluster deployer, then SHC members
4. Standalone search heads
5. Indexers (rolling, via the cluster manager)
6. Heavy forwarders
7. Universal forwarders

Confirm this against the documentation for the target version — the ordering has been
adjusted between releases, particularly around search head and indexer sequencing.

Practical points:

- **Splunk supports running mixed versions temporarily** during an upgrade, within
  limits — generally newer search heads with older indexers, not the reverse. Do not
  leave a deployment mixed longer than the upgrade window.
- **Take a full `etc` backup on each instance first.** The upgrade migrates
  configuration; a failed migration is far easier to recover from with the original.
- **Enable maintenance mode on the cluster manager** before upgrading peers, and
  disable it after.
- **Test on a non-production instance** with a copy of the real configuration, not a
  clean install. Upgrade problems come from accumulated custom config, not from the
  binary.

Post-upgrade verification:

```bash
splunk version
splunk btool check
splunk show cluster-status --verbose
```

```spl
index=_internal sourcetype=splunkd (ERROR OR WARN) log_level IN (ERROR, WARN) earliest=-1h
| stats count BY component, host
| sort - count
```

A burst of new `WARN`/`ERROR` components after an upgrade is the signal that something
in the old configuration is no longer valid — deprecated settings usually surface here
rather than blocking startup.

## Rolling restarts

On an indexer cluster:

```bash
# On the manager
splunk enable maintenance-mode
# ... perform work ...
splunk rolling-restart cluster-peers
splunk show cluster-status --verbose      # wait for all peers Up and searchable
splunk disable maintenance-mode
```

`splunk rolling-restart cluster-peers -restart-inactivity-timeout <sec>` bounds how long
to wait per peer.

To take a single peer down cleanly:

```bash
splunk offline                            # graceful; waits for searches, reassigns primaries
splunk offline --enforce-counts           # also re-replicates before leaving
```

`splunk offline` matters. Killing a peer instead triggers the cluster to treat it as
failed and start replicating its buckets elsewhere — a fixup storm that saturates the
replication network and can take hours on a large cluster.

**Disabling maintenance mode afterwards is not optional.** Left enabled, the cluster
stops self-healing: a peer that genuinely fails is not compensated for, and the
deployment quietly loses its redundancy. Check for it when inheriting a platform:

```spl
| rest /services/cluster/manager/info
| table maintenance_mode, active_bundle.checksum, latest_bundle.checksum
```

On a search head cluster:

```bash
splunk rolling-restart shcluster-members
splunk show shcluster-status
```

## Backup

What actually needs backing up, in order of importance:

| What | Where | How |
|---|---|---|
| Configuration | `$SPLUNK_HOME/etc` | File-level copy, per instance |
| KV store | search heads | `splunk backup kvstore` |
| Indexed data | `$SPLUNK_DB` | Bucket-level, cold and warm only |
| Search artifacts | `var/run/splunk/dispatch` | Usually not worth backing up |

**Configuration** is the critical one and the cheapest. `$SPLUNK_HOME/etc` is small.
Back it up on every instance, on a schedule, and keep it in version control if possible
— an inherited platform whose config history is a tarball from 2021 is a real handicap.

```bash
tar czf splunk-etc-$(hostname)-$(date +%F).tar.gz -C $SPLUNK_HOME etc
```

**KV store** holds lookups backed by collections, and on a search head cluster it holds
a lot of app state:

```bash
splunk backup kvstore -archiveName kvstore_$(date +%F)
```

**Indexed data**: hot buckets are open files and must not be copied while Splunk is
running. Either roll them first, or accept backing up warm and cold only:

```bash
splunk _internal call /data/indexes/<index>/roll-hot-buckets -auth admin:<pw>
```

On a cluster with RF > 1, the replication is itself a form of resilience against single
node loss — but it is not a backup. It does not protect against deletion, a bad
retention change, or corruption that replicates.

## Restore and thawing

Restoring frozen (archived) buckets:

```bash
# 1. Copy the bucket into the index's thawedPath
cp -r /archive/splunk/my_index/db_1234567890_1234567800_42 \
      $SPLUNK_DB/my_index/thaweddb/

# 2. Rebuild the index files
splunk rebuild $SPLUNK_DB/my_index/thaweddb/db_1234567890_1234567800_42

# 3. Make it searchable
splunk _internal call /data/indexes/my_index/rebuild-metadata-and-manifests
```

The restored data appears in searches over its **original** time range, not the restore
date. Users looking for it "today" will not find it — tell them the time range.

Thawed buckets are not subject to the index's retention settings; they stay until
manually removed. That is convenient for an investigation and a slow leak if forgotten.

## Health monitoring

The Monitoring Console (Settings → Monitoring Console) is the built-in view. Configure
it in distributed mode with all instances as search peers, and set the server roles
correctly — an MC with mislabelled roles reports nonsense.

The platform health endpoint:

```spl
| rest /services/server/health/splunkd/details
```

Searches worth having as scheduled alerts on any platform you operate:

```spl
# Indexing queues blocked
index=_internal source=*metrics.log group=queue earliest=-15m
| eval fill_pct = round(current_size/max_size*100, 0)
| stats max(fill_pct) AS max_fill BY host, name
| where max_fill > 90
```

```spl
# Scheduled searches being skipped
index=_internal sourcetype=scheduler status=skipped earliest=-1h
| stats count BY savedsearch_name, reason
| where count > 0
```

```spl
# Peers not searchable
| rest /services/cluster/manager/peers
| search is_searchable=0
| table label, status, site
```

```spl
# Forwarders that stopped reporting
index=_internal source=*metrics.log group=tcpin_connections earliest=-24h
| stats latest(_time) AS last_seen BY hostname
| eval hours_silent = round((now() - last_seen)/3600, 1)
| where hours_silent > 2
```

That last one catches the failure nobody notices: a forwarder that stops sending does
not generate an error anywhere. The absence of data is the only signal, and absence does
not alert unless something is looking for it.

## Routine hygiene

Worth doing on a schedule, and worth auditing when taking over a platform:

- **`splunk btool check`** — catches invalid stanzas that are silently ignored.
- **Review `_internal` errors weekly** — recurring `ERROR` components indicate
  something broken that nobody has reported.
- **Check maintenance mode is off** and bundle checksums match.
- **Check disk headroom** on all index volumes against the volume limits, not just the
  filesystem.
- **Review licence trend** monthly against entitlement, with enough lead time to act.
- **Verify backups restore.** An untested backup is a hypothesis.
- **Review orphaned scheduled searches** — searches owned by users who have left keep
  running and consuming concurrency:

```spl
| rest /services/saved/searches
| search is_scheduled=1
| table title, eai:acl.owner, cron_schedule, next_scheduled_time
| sort eai:acl.owner
```
