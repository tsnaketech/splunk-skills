# Indexes, buckets and retention

**This file contains the settings that destroy data.** Retention is enforced by
deletion. There is no undo and no backup unless one was explicitly configured.

## Contents

- [Bucket lifecycle](#bucket-lifecycle)
- [indexes.conf anatomy](#indexesconf-anatomy)
- [Retention: the two limits that race](#retention-the-two-limits-that-race)
- [Volumes](#volumes)
- [Archiving instead of deleting](#archiving-instead-of-deleting)
- [Sizing an index](#sizing-an-index)
- [SmartStore](#smartstore)
- [Operational commands](#operational-commands)

## Bucket lifecycle

Data moves through stages, each a directory on disk:

```
hot ──→ warm ──→ cold ──→ frozen
 │        │        │         │
 │        │        │         └─ deleted, or archived if configured
 │        │        └─ coldPath — usually cheaper/slower storage
 │        └─ homePath — same volume as hot
 └─ homePath — open for writing, one or more per index
```

- **Hot** — actively written. Rolls to warm on `maxDataSize`, on restart, or when
  `maxHotBuckets` is exceeded.
- **Warm** — closed, searchable, still in `homePath`. Rolls to cold when
  `maxWarmDBCount` or `homePath.maxDataSizeMB` is reached.
- **Cold** — searchable, in `coldPath`. Rolls to frozen on the retention limits below.
- **Frozen** — **removed from the index**. Deleted outright unless `coldToFrozenDir` or
  `coldToFrozenScript` is set.

Frozen is not a searchable tier. Data that reaches frozen is gone from Splunk, whatever
happens to the files.

## indexes.conf anatomy

```ini
[my_index]
homePath   = $SPLUNK_DB/my_index/db
coldPath   = $SPLUNK_DB/my_index/colddb
thawedPath = $SPLUNK_DB/my_index/thaweddb

# Retention — see the warning below
maxTotalDataSizeMB    = 500000
frozenTimePeriodInSecs = 7776000        # 90 days

# Bucket behaviour
maxDataSize        = auto_high_volume   # 10GB on 64-bit; "auto" = 750MB
maxHotBuckets      = 10
maxWarmDBCount     = 300
homePath.maxDataSizeMB = 100000

# Archiving instead of deletion
coldToFrozenDir = /archive/splunk/my_index

repFactor = auto                        # required for clustered indexes
```

`thawedPath` is mandatory even if never used — Splunk refuses to start without it.

On an indexer cluster, **every index needs `repFactor = auto`**, otherwise it is not
replicated. An index created without it exists on one peer only, and the data is lost
when that peer fails. This omission is common and silent.

## Retention: the two limits that race

`maxTotalDataSizeMB` and `frozenTimePeriodInSecs` both apply. **Whichever is reached
first wins.** This is the single most misunderstood pair of settings in Splunk
administration.

The classic failure:

```ini
[compliance_index]
frozenTimePeriodInSecs = 220752000      # 7 years, as required by policy
# maxTotalDataSizeMB not set → defaults to 500000 (500 GB)
```

At 1 GB/day this index silently starts deleting data after ~500 days, not 7 years. No
error, no warning. The compliance requirement is quietly unmet, and it is discovered
during an audit.

**Whenever setting a time-based retention, set the size limit explicitly too** — high
enough that time is what actually governs, and monitored so it never becomes the binding
constraint.

Defaults worth knowing:

| Setting | Default | Meaning |
|---|---|---|
| `frozenTimePeriodInSecs` | 188697600 | ~6 years |
| `maxTotalDataSizeMB` | 500000 | 500 GB |
| `maxDataSize` | auto (750 MB) | Hot bucket roll size |
| `maxWarmDBCount` | 300 | Warm buckets before rolling to cold |

Note also that `frozenTimePeriodInSecs` is evaluated against the **newest** event in a
bucket, not the oldest. A bucket spanning a wide time range persists until its most
recent event ages out — which is why a badly parsed timestamp (an event dated 2038)
can pin a bucket forever. See `splunk-troubleshooting` for detecting that.

## Volumes

Volumes cap total disk usage across several indexes, which is what you actually want on
a shared filesystem:

```ini
[volume:primary]
path = /opt/splunk/var/lib/splunk
maxVolumeDataSizeMB = 2000000

[volume:cold]
path = /mnt/slow_storage/splunk
maxVolumeDataSizeMB = 10000000

[my_index]
homePath = volume:primary/my_index/db
coldPath = volume:cold/my_index/colddb
thawedPath = $SPLUNK_DB/my_index/thaweddb
```

When a volume fills, Splunk rolls the **oldest buckets across all indexes on that
volume** to frozen — regardless of each index's own retention settings. One noisy index
can therefore evict another index's data.

Leave headroom: size volumes to about 80–85% of the actual filesystem, so the disk
never fills before Splunk starts managing it. A full disk stops indexing entirely.

## Archiving instead of deleting

```ini
[my_index]
coldToFrozenDir = /archive/splunk/my_index
```

Splunk copies the bucket there before removing it from the index. Things to know:

- **Splunk does not manage the archive.** It never cleans it up; capacity is the
  admin's problem, and it will fill.
- **Archived data is not searchable.** Restoring means copying a bucket into
  `thawedPath` and running `splunk rebuild`, then it appears in searches over its
  original time range.
- **A script alternative** (`coldToFrozenScript`) allows pushing to object storage, but
  a failing script silently loses buckets. Test it, monitor it, and make it fail loudly.

If retention is a compliance requirement, archiving to a managed store is usually the
right answer rather than an ever-growing `frozenTimePeriodInSecs`.

## Sizing an index

Rough model, adequate for planning:

```
daily_indexed_volume × retention_days × (1 + replication_copies) × compression_ratio
```

- **Compression**: raw data compresses to roughly 15% of original; the tsidx index adds
  roughly 35%. Total on-disk is commonly **~50% of the raw ingested volume** — but this
  varies enormously with data type. Verbose JSON with high-cardinality fields can exceed
  100%; syslog can fall well below 50%.
- **Replication**: on a cluster, multiply by the replication factor. RF=3 means three
  copies of the raw data. Search factor copies add the tsidx again.

Measure rather than assume, on real data:

```spl
| dbinspect index=my_index
| stats sum(sizeOnDiskMB) AS disk_mb, sum(rawSize) AS raw_bytes
| eval ratio = round(disk_mb / (raw_bytes/1024/1024), 2)
```

Current usage and growth per index:

```spl
| dbinspect index=*
| stats sum(sizeOnDiskMB) AS mb, count AS buckets,
        min(startEpoch) AS oldest, max(endEpoch) AS newest BY index
| eval oldest = strftime(oldest, "%F"), newest = strftime(newest, "%F")
| eval gb = round(mb/1024, 1)
| sort - gb
```

## SmartStore

SmartStore moves warm and cold data to object storage (S3-compatible), keeping a local
cache. It changes the model substantially:

- **`coldPath` becomes meaningless** — there is no cold tier. Configuring both is a
  configuration error.
- Retention is driven by the remote store, and local disk is a cache sized for the
  working set rather than the full dataset.
- Search performance depends on cache hit rate; searches over cold data pay a fetch
  cost.
- Migration from classic indexes is **one-way**.

Do not propose SmartStore as a casual optimization. It is an architectural decision with
real operational implications, and it should be evaluated against measured search
patterns — how much of the data is actually searched, and how often.

## Operational commands

```bash
# List indexes and their settings, as merged
splunk btool indexes list --debug

# Disk usage per index (from the CLI)
splunk list index

# Force a hot bucket to roll (useful before backup)
splunk _internal call /data/indexes/<index>/roll-hot-buckets -auth admin:<pw>

# Rebuild a bucket's index files (after thawing)
splunk rebuild /opt/splunk/var/lib/splunk/my_index/thaweddb/<bucket>

# Remove data — irreversible
splunk clean eventdata -index test_index      # requires a stop, use on test only
```

`splunk clean eventdata` deletes everything in the index and requires Splunk to be
stopped. It has no confirmation beyond the prompt and no recovery. Restrict it to test
environments; on production, use `| delete` (which only hides data from search) or a
retention change.

To find what a retention change would remove **before** applying it:

```spl
| dbinspect index=my_index
| eval age_days = round((now() - endEpoch) / 86400, 0)
| where age_days > 90
| stats count AS buckets, sum(sizeOnDiskMB) AS mb, min(startEpoch) AS oldest_event
| eval oldest_event = strftime(oldest_event, "%F"), gb = round(mb/1024,1)
```

Run this before every retention reduction. It converts an abstract setting into a
concrete number of gigabytes and a date, which is what makes the consequence visible to
whoever signs off on it.
