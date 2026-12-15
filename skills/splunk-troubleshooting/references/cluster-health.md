# Cluster health

## Contents

- [Establishing cluster state](#establishing-cluster-state)
- [Search factor and replication factor not met](#search-factor-and-replication-factor-not-met)
- [Fixup tasks](#fixup-tasks)
- [Maintenance mode left on](#maintenance-mode-left-on)
- [Bundle mismatches](#bundle-mismatches)
- [Peers that will not join](#peers-that-will-not-join)
- [Search head cluster](#search-head-cluster)
- [Excess buckets](#excess-buckets)

## Establishing cluster state

Start here, always:

```bash
splunk show cluster-status --verbose
```

Or from a search head:

```spl
| rest /services/cluster/manager/info
| table maintenance_mode, indexing_ready_flag, rolling_restart_flag,
        active_bundle.checksum, latest_bundle.checksum,
        replication_factor_met, search_factor_met
```

```spl
| rest /services/cluster/manager/peers
| table label, status, site, is_searchable, bucket_count, replication_count, last_heartbeat
| sort label
```

Four things in that output tell you most of what matters:

- `maintenance_mode` — if `1` and no work is in progress, self-healing is disabled.
- `replication_factor_met` / `search_factor_met` — if `0`, the cluster is not meeting
  its own redundancy guarantee.
- `is_searchable` per peer — a peer up but not searchable serves no searches.
- `last_heartbeat` — a stale heartbeat means the manager has lost contact.

## Search factor and replication factor not met

Both being unmet means the cluster currently has fewer copies than configured. This is
normal briefly after a peer restart, and a problem if it persists.

```spl
| rest /services/cluster/manager/indexes
| search is_searchable=0
| table title, is_searchable, num_buckets, replicated_copies_tracker.*, searchable_copies_tracker.*
```

Causes, in order of frequency:

- **A peer is down** and its buckets have not been re-replicated yet.
- **Not enough peers to satisfy RF.** RF=3 with three peers means losing one makes RF
  unmeetable until it returns. This is a design problem, not an incident — a cluster
  should have more peers than its RF.
- **Disk full on a peer**, so replication cannot write.
- **Maintenance mode is on**, so fixup is deliberately suspended.
- **Replication port blocked** between peers (9887 by default) — often after a firewall
  change.

Check disk before anything else; it is both the most common and the easiest to confirm:

```spl
index=_introspection component=DiskObjects earliest=-1h
| stats latest(data.available) AS avail_mb, latest(data.capacity) AS cap_mb
        BY host, data.mount_point
| eval pct_used = round((cap_mb - avail_mb)/cap_mb*100, 1)
| where pct_used > 85
| sort - pct_used
```

## Fixup tasks

Fixup is the cluster repairing itself. Pending tasks are normal; a queue that does not
drain is not.

```bash
splunk list fixup-tasks
```

```spl
| rest /services/cluster/manager/fixup
| stats count BY level, reason
| sort - count
```

Levels: `generation`, `replication_factor`, `search_factor`, `data_safety`.

A fixup queue that stays large usually means one of: a peer is down and not coming back
(remove it from the cluster deliberately), disk is full somewhere, or the replication
network is saturated.

**Avoiding fixup storms is the operational point here.** A peer killed rather than taken
offline with `splunk offline` triggers full re-replication of everything it held. On a
large cluster that saturates the replication network for hours and degrades search
throughout. See `splunk-ops/references/maintenance.md`.

```spl
index=_internal sourcetype=splunkd component IN (CMMaster, CMPeer, BucketReplicator)
    (WARN OR ERROR) log_level IN (WARN, ERROR) earliest=-24h
| stats count BY host, component, message
| sort - count
```

## Maintenance mode left on

Worth checking explicitly on any inherited platform. Maintenance mode suspends bucket
fixup — enabled during planned work and easy to forget afterwards. Left on, the cluster
silently stops self-healing: a peer that genuinely fails is never compensated for, and
the redundancy the deployment is paying for does not exist.

```spl
| rest /services/cluster/manager/info
| table maintenance_mode, indexing_ready_flag
```

```bash
splunk disable maintenance-mode
```

There is no alert for this by default. It is a good candidate for a scheduled check on
any cluster you operate.

## Bundle mismatches

```spl
| rest /services/cluster/manager/info
| eval match = if('active_bundle.checksum' == 'latest_bundle.checksum', "in sync", "MISMATCH")
| table match, active_bundle.checksum, latest_bundle.checksum
```

A mismatch means a bundle push has not fully applied. Peers may be mid-restart, or one
failed to accept the bundle.

```bash
splunk show cluster-bundle-status
splunk validate cluster-bundle
```

This is the first thing to check when a configuration change on a cluster "did not
work". The config is correct on the manager, and the peers are still running the
previous bundle.

Validating before pushing avoids the worst version of this — a bad bundle that restarts
peers into a broken configuration.

## Peers that will not join

```spl
index=_internal sourcetype=splunkd component IN (CMPeer, CMMaster) (WARN OR ERROR) log_level IN (WARN, ERROR) earliest=-1h
| table _time, host, component, message
| sort - _time
```

Causes:

- **`pass4SymmKey` mismatch** between manager and peer. The most common cause, and the
  log message is not especially clear about it. Compare the setting on both sides —
  note it is stored encrypted, so compare behaviour rather than the file contents.
- **Wrong `manager_uri`** on the peer, or DNS not resolving.
- **Port 8089 blocked** between peer and manager.
- **Replication port not configured** on the peer (`[replication_port://9887]`).
- **Version incompatibility** — a peer on a much older version than the manager.

```bash
# On the peer
splunk btool server list clustering --debug
splunk list cluster-config
```

## Search head cluster

```bash
splunk show shcluster-status --verbose
```

```spl
| rest /services/shcluster/status
| table captain.label, captain.dynamic_captain, captain.elected_at_time
```

Things that go wrong:

- **No captain elected** — the cluster has lost quorum. With three members, two must be
  up. Below quorum the cluster stops replicating and scheduled searches stop.
- **Members out of sync** — knowledge object replication is failing. Check the
  replication port and disk space.
- **KV store in a bad state** — degrades everything on the search heads:

```bash
splunk show kvstore-status
```

```spl
index=_internal sourcetype=splunkd component=KVStore* (WARN OR ERROR) log_level IN (WARN, ERROR) earliest=-24h
| stats count BY host, message
```

A KV store that will not start on a member usually needs a resync from a healthy member;
that procedure is version-specific, so check the documentation for the deployed version
rather than improvising.

## Excess buckets

Copies beyond what RF and SF require, usually left after a peer returned:

```bash
splunk list excess-buckets
splunk remove excess-buckets
```

Harmless functionally, but they consume disk. On a cluster tight on space this is a
quick win worth checking — it is not unusual to recover a meaningful percentage after a
period of peer instability.

Confirm what would be removed before running it on a production cluster; the command
acts immediately.
