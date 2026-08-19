# Architecture and topology

## Contents

- [Components and roles](#components-and-roles)
- [Choosing a topology](#choosing-a-topology)
- [Indexer clustering](#indexer-clustering)
- [Search head clustering](#search-head-clustering)
- [Forwarders](#forwarders)
- [Ports](#ports)
- [Documenting an existing deployment](#documenting-an-existing-deployment)

## Components and roles

A Splunk instance is a single binary; its *role* is what its configuration makes it do.
One machine can hold several roles in small deployments.

| Role | Function | Scales with |
|---|---|---|
| Indexer (peer) | Parses, indexes, stores, searches its own data | Ingest volume |
| Search head | Parses searches, distributes them, merges results | Concurrent users/searches |
| Universal forwarder | Collects and forwards, minimal processing | Number of endpoints |
| Heavy forwarder | Collects, **parses**, routes, forwards | Parsing/routing needs |
| Cluster manager | Coordinates indexer cluster, distributes bundles | One (plus standby) |
| SHC deployer | Distributes apps to search head cluster members | One |
| Deployment server | Distributes apps to forwarders | Number of clients |
| License manager | Tracks ingest against entitlement | One |
| Monitoring Console | Monitors the whole deployment | One |

The management roles (cluster manager, deployer, deployment server, license manager,
MC) are frequently colocated on a single utility server in mid-sized deployments. That
is normal and supported, with one caveat: a deployment server with many thousands of
clients needs its own machine.

**Heavy forwarder versus universal forwarder** is the choice that most affects
behaviour. A UF forwards essentially raw; parsing happens on the indexer. An HF parses
locally, which lets it route, filter to `nullQueue` before the data crosses the network,
and mask sensitive text before it leaves the source network — at a much higher CPU cost
per host. Use UFs by default; introduce HFs for a specific reason.

## Choosing a topology

| Deployment | When it fits | Notes |
|---|---|---|
| Single instance | < ~20 GB/day, few users, non-critical | Everything on one host |
| Distributed, non-clustered | Moderate volume, no HA requirement | Separate SH and indexers |
| Indexer cluster | Data availability matters | RF/SF copies, needs a manager |
| Indexer + search head cluster | HA on both tiers, many users | Adds deployer and captain election |
| Multi-site cluster | Geographic redundancy, site affinity | Substantially more complex |

The honest guidance: do not cluster because clustering is available. A cluster
multiplies storage by the replication factor, adds a manager to keep alive, and turns
every configuration change into a bundle push. It is justified by an availability
requirement, not by scale alone — scale is served by adding indexers to a non-clustered
deployment too.

Ask what the actual requirement is: tolerating an indexer failure without data loss, or
just handling more volume? They lead to different answers.

## Indexer clustering

Two numbers define the behaviour:

- **Replication Factor (RF)** — how many copies of the raw data exist. RF=3 tolerates 2
  simultaneous peer failures.
- **Search Factor (SF)** — how many of those copies are *searchable* (have tsidx files).
  SF ≤ RF. SF=2 means two peers can serve searches for a given bucket.

Storage cost is driven by RF for raw data and SF for index files. RF=3/SF=2 is a common
balance; RF=2/SF=2 is the practical minimum for meaningful redundancy.

```ini
# server.conf on the cluster manager
[clustering]
mode = manager
replication_factor = 3
search_factor = 2
pass4SymmKey = <shared secret>
cluster_label = prod_cluster
```

```ini
# server.conf on each peer
[clustering]
mode = peer
manager_uri = https://manager.example.com:8089
pass4SymmKey = <same shared secret>
[replication_port://9887]
```

Points that cause real incidents:

- **`pass4SymmKey` must match** across manager and peers. A mismatch means peers never
  join, and the error is not obvious in the logs.
- **Every index needs `repFactor = auto`** in `indexes.conf`. Without it the index is
  not replicated at all.
- **Take peers offline gracefully** with `splunk offline`, never `kill`. An abrupt
  departure triggers a full fixup cycle — the cluster re-replicates buckets it did not
  need to.
- **The manager is a single point of coordination.** If it is down, searches continue
  but bundle pushes and fixups stop. Plan for it.

Cluster state:

```bash
splunk show cluster-status --verbose
splunk list cluster-peers
splunk list excess-buckets
```

## Search head clustering

Three or more members with an elected captain, sharing knowledge objects and search
artifacts.

- **Minimum 3 members** — the captain election needs a majority. Two members cannot form
  a quorum and the cluster is not viable.
- **The deployer is not a member.** It pushes apps into the cluster and sits outside it.
- **Knowledge objects replicate between members automatically**; apps do not — those
  come from the deployer.
- **A load balancer** in front is normal, with session stickiness.

The common mistake is editing an app on one member. Members replicate knowledge objects
(saved searches, dashboards created through the UI) but not app filesystem content. The
edit survives until the next deployer push, then vanishes.

## Forwarders

Universal forwarders connect to indexers directly, load-balanced:

```ini
# outputs.conf on the forwarder
[tcpout]
defaultGroup = primary_indexers

[tcpout:primary_indexers]
server = idx1.example.com:9997, idx2.example.com:9997, idx3.example.com:9997
autoLBFrequency = 30
useACK = true
```

- **`autoLBFrequency`** — the forwarder switches indexer every N seconds, spreading data
  across the tier. Long-running single events can be split awkwardly; that is what
  `forceTimebasedAutoLB` addresses in older versions.
- **`useACK = true`** guarantees the indexer confirmed receipt before the forwarder
  discards data. It costs throughput and memory. Enable it where data loss is
  unacceptable; leave it off for high-volume, low-value telemetry.
- **`maxKBps` defaults to 256 KB/s on universal forwarders** — a throttle, not a limit
  of the software. On a host generating more than ~20 GB/day this silently caps
  ingestion and creates permanent lag. Raise it (or set `0` for unlimited) on
  high-volume sources. This is one of the most common causes of "data is late".

Indexer discovery via the cluster manager avoids maintaining the server list on every
forwarder:

```ini
[indexer_discovery:manager1]
manager_uri = https://manager.example.com:8089
pass4SymmKey = <secret>

[tcpout:primary_indexers]
indexerDiscovery = manager1
```

## Ports

| Port | Purpose | Direction |
|---|---|---|
| 8000 | Splunk Web | Users → search heads |
| 8089 | Management/REST | Between all instances |
| 9997 | Receiving (S2S) | Forwarders → indexers |
| 8088 | HTTP Event Collector | Sources → HEC endpoint |
| 8191 | KV store (mongod) | SHC members |
| 9887 | Cluster replication | Peer → peer |
| 8065 | App key value store / app server | Internal |

Firewall reviews routinely miss 9887 (peer-to-peer replication) and 8191 (KV store
between SHC members), because they are only used between servers rather than by users.

## Documenting an existing deployment

When taking over a platform, establish the facts before touching anything:

```spl
| rest /services/server/info
| table splunk_server, version, server_roles, numberOfCores, physicalMemoryMB, os_name
```

```spl
| rest /services/search/distributed/peers
| table title, status, version, build
```

```spl
| rest /services/cluster/manager/peers
| table label, status, site, is_searchable, bucket_count
```

Ingest volume by index over the last 30 days:

```spl
index=_internal source=*license_usage.log type=Usage earliest=-30d@d
| eval gb = b/1024/1024/1024
| timechart span=1d sum(gb) AS gb BY idx limit=20
```

That last search is usually the most informative single thing to run on an unfamiliar
platform: it shows what is actually being ingested, in what proportion, and whether it
is growing. Start there.
