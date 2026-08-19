# Distributing configuration

Config that is valid but sitting on the wrong tier does nothing, silently. This file is
about getting it to the right place.

## Contents

- [Deployment server](#deployment-server)
- [serverclass.conf](#serverclassconf)
- [Indexer cluster bundles](#indexer-cluster-bundles)
- [Search head cluster deployer](#search-head-cluster-deployer)
- [What must not be distributed where](#what-must-not-be-distributed-where)
- [App precedence in practice](#app-precedence-in-practice)
- [Verifying a deployment landed](#verifying-a-deployment-landed)

## Deployment server

Distributes apps to forwarders (and to non-clustered instances, though that is less
common).

```
$SPLUNK_HOME/etc/deployment-apps/
├── org_all_forwarder_outputs/
│   └── local/outputs.conf
├── org_linux_inputs/
│   └── local/inputs.conf
└── Splunk_TA_nix/
    └── local/inputs.conf
```

Clients are configured to phone home:

```ini
# deploymentclient.conf on the forwarder
[deployment-client]
[target-broker:deploymentServer]
targetUri = deployserver.example.com:8089
```

Push after editing:

```bash
splunk reload deploy-server
splunk reload deploy-server -class <serverclass_name>    # narrower, faster
```

Naming convention matters more than it looks. A scheme like
`org_<scope>_<component>_<purpose>` (`org_all_forwarder_outputs`,
`org_linux_uf_inputs`) makes serverclass membership readable and precedence
predictable. Inherited platforms with app names like `test2` and `newapp_final` are
painful precisely because neither is knowable without opening them.

## serverclass.conf

Maps apps to sets of clients:

```ini
[serverClass:linux_forwarders]
whitelist.0 = *.linux.example.com
whitelist.1 = 10.20.30.*
blacklist.0 = *.legacy.example.com
restartSplunkd = true

[serverClass:linux_forwarders:app:Splunk_TA_nix]
stateOnClient = enabled

[serverClass:linux_forwarders:app:org_linux_inputs]
stateOnClient = enabled
```

- **`whitelist`/`blacklist` match hostname, IP, DNS name, or client name**, and
  blacklist wins over whitelist.
- **`restartSplunkd = true`** restarts the client after deployment. Necessary for
  `inputs.conf` changes; disruptive if the serverclass covers thousands of hosts at
  once — they all restart on their next phone-home.
- **`stateOnClient`**: `enabled`, `disabled`, or `noop` (deploy but leave the existing
  enabled/disabled state alone).
- **`machineTypesFilter`** targets by platform: `linux-x86_64`, `windows-x64`.

A client can belong to several serverclasses and receive several apps; precedence then
follows the usual app-directory ASCII ordering on the client.

Check which clients are actually connected and what they have:

```spl
index=_internal sourcetype=splunkd component=DeployedApplication earliest=-24h
| stats latest(_time) AS last_deploy BY host, app
| eval last_deploy = strftime(last_deploy, "%F %T")
```

Or from the UI: Settings → Forwarder Management, which lists clients, their last
phone-home, and their apps. A forwarder that stopped phoning home still runs its last
received config — it does not fail loudly.

## Indexer cluster bundles

Apps for clustered indexers go on the **manager**, never on the peers:

```
$SPLUNK_HOME/etc/manager-apps/          # 9.x  (master-apps/ in 8.x)
├── _cluster/
│   └── local/indexes.conf
├── org_all_indexes/
└── Splunk_TA_windows/
```

```bash
splunk validate cluster-bundle                        # check before pushing
splunk apply cluster-bundle --answer-yes
splunk show cluster-bundle-status
```

Behaviour to plan for:

- **The push replaces the peers' `slave-apps/` (or `peer-apps/`) directory.** Anything
  edited directly on a peer is lost.
- **Some bundle changes trigger a rolling restart of the peers** automatically —
  index-time settings do. Validate first and push during a maintenance window.
- **`validate cluster-bundle` catches config errors** before they reach the peers. Use
  it every time; a bad bundle that restarts peers into a broken state is a bad evening.

`_cluster` is the conventional app for cluster-wide `indexes.conf`. Keeping index
definitions there rather than scattered across TAs makes retention auditable in one
place — worth enforcing when taking over a platform.

## Search head cluster deployer

```
$SPLUNK_HOME/etc/shcluster/apps/
├── org_all_search_base/
└── Splunk_SA_CIM/
```

```bash
splunk apply shcluster-bundle -target https://<any_member>:8089 -auth admin:<pw>
```

- **`-target` is any single member**; the captain distributes to the rest.
- **The deployer must not be a cluster member.**
- **A push may trigger a rolling restart** of members depending on what changed.
- **User-created knowledge objects live in the members' replicated state**, not in the
  deployer's apps. Pushing an app does not overwrite dashboards users made in the UI,
  but pushing an app that contains a `savedsearches.conf` with the same name as a
  user's saved search creates a confusing precedence situation. Keep deployer apps for
  platform content, and let users own their own.
- **`pushMode = local` (`[shclustering]` stanza in the app's `local/app.conf` on the
  deployer) keeps the pushed content in members' `local/` instead of merging it into
  `default/`.** This is stable for a long time, but is not guaranteed to stay that way
  across a Splunk upgrade or a deployer re-init — a documented case moved a `local`
  directory's content into `default` after roughly two years of unchanged behaviour,
  which silently changes precedence (`local` normally wins over `default`) and can
  surface as configuration that "used to work" suddenly reverting or duplicating. See
  https://splunk.my.site.com/customer/s/article/SHC-App-deployed-with-deployer-push-mode-local-only.
  If an app on the deployer relies on `pushMode = local`, verify after every Splunk
  upgrade (with `btool`, per [App precedence in practice](#app-precedence-in-practice))
  that the setting and the resulting merge behaviour are still what you expect —
  do not assume a two-year-stable push mode stays stable through an upgrade.

## What must not be distributed where

| Config | Correct tier | Consequence of getting it wrong |
|---|---|---|
| `indexes.conf` | Indexers (cluster manager) | Index missing → data to `lastChanceIndex` or dropped |
| Index-time `props.conf`/`transforms.conf` | Indexers or HF | Parsing silently never happens |
| Search-time extractions | Search heads | Fields missing in searches |
| `inputs.conf` monitors | Forwarders | No collection |
| `outputs.conf` | Forwarders | No forwarding |
| `authorize.conf` | Search heads | Permissions not applied |
| `limits.conf` search settings | Search heads | Limits unchanged |
| `limits.conf` indexing settings | Indexers | Limits unchanged |

The most frequent real-world error: deploying a TA to universal forwarders only, and
expecting the parsing it contains to work. UFs do not parse. The TA needs to be on the
indexers as well — usually the same TA, deployed to both tiers, with inputs enabled only
on the forwarders.

The second most frequent: creating an index on the search head instead of the indexers.
Searches then report no results while data arrives elsewhere.

## App precedence in practice

Apps are merged in ASCII order of directory name, later winning. Consequences:

- `org_zz_overrides` beats `Splunk_TA_nix` — uppercase sorts before lowercase, and `z`
  after `S`... in practice, verify rather than reason about ASCII rules.
- **Always verify with `btool`** rather than predicting:

```bash
splunk btool props list my:sourcetype --debug
```

To deliberately override a vendor TA, the maintainable pattern is a separate app whose
name sorts last, containing only the overridden stanzas — never editing the TA itself,
which an upgrade will overwrite.

## Verifying a deployment landed

Never assume a push worked. Check on the target:

```bash
# On the target instance
ls -la $SPLUNK_HOME/etc/apps/
splunk btool <conf> list --debug | grep <expected_setting>
```

From a search head, across the deployment:

```spl
| rest /services/apps/local splunk_server=*
| table splunk_server, title, version, disabled
| search title="org_*"
```

For cluster bundle state:

```spl
| rest /services/cluster/manager/info
| table active_bundle.checksum, latest_bundle.checksum, maintenance_mode
```

When `active_bundle` and `latest_bundle` checksums differ, the push has not fully
applied — peers are still catching up, or one failed. That divergence is the thing to
check when a config change "didn't work" on a cluster.
