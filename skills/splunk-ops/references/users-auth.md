# Users, roles and authentication

## Contents

- [The role model](#the-role-model)
- [authorize.conf](#authorizeconf)
- [Restricting data access](#restricting-data-access)
- [Resource limits per role](#resource-limits-per-role)
- [Capabilities worth guarding](#capabilities-worth-guarding)
- [LDAP](#ldap)
- [SAML](#saml)
- [Knowledge object permissions](#knowledge-object-permissions)
- [Auditing access](#auditing-access)

## The role model

Splunk authorization has three layers, and confusing them causes most access problems:

1. **Capabilities** — what actions a user may perform (`search`, `edit_user`,
   `admin_all_objects`). Boolean, granted through roles.
2. **Index access** — which indexes a role may search. Independent of capabilities.
3. **Knowledge object permissions** — who can see and edit a given saved search,
   dashboard, or lookup. Per-object, set in the UI or `.meta` files.

A user with the `search` capability but no index access can search nothing. A user with
index access but no permission on a dashboard cannot open it. Both look like "it's
broken" from the user's side, and they need different fixes.

Built-in roles: `admin`, `power`, `user`, `can_delete`, `splunk-system-role`.
`can_delete` exists separately because the `delete` capability is deliberately not in
`admin` — deleting data is meant to be a conscious grant.

## authorize.conf

```ini
[role_soc_analyst]
importRoles = user
srchIndexesAllowed = security;firewall;proxy;wineventlog
srchIndexesDefault = security;firewall
srchMaxTime = 3600
srchJobsQuota = 10
rtSrchJobsQuota = 2
srchDiskQuota = 5000
cumulativeSrchJobsQuota = 30

rtsearch = enabled
schedule_search = enabled
list_storage_passwords = disabled
```

`importRoles` inherits capabilities and index access from another role. It is additive
and cannot subtract — a role importing `user` cannot then remove a capability `user`
grants. To build a restricted role, inherit from something minimal and add, rather than
inheriting broadly and trying to take away.

Deploy `authorize.conf` to **search heads** (all SHC members via the deployer). It has
no effect on indexers.

## Restricting data access

Three mechanisms, increasingly granular:

**Index level** — the primary control:

```ini
srchIndexesAllowed = security;firewall
srchIndexesDefault = security
```

`srchIndexesDefault` is what gets searched when the user omits `index=`. Setting it
narrowly is a real performance protection, not just a security one — it stops
accidental `index=*` searches across the whole platform.

**Search filter** — appended to every search the role runs:

```ini
[role_emea_analyst]
srchFilter = region=EMEA OR region=GLOBAL
```

Treat `srchFilter` with care. It relies on the field existing and being correct on every
event; an event missing `region` is invisible to this role, which may or may not be the
intent. It is a usable partition for multi-tenancy but not a strong security boundary —
a user who can write searches can often find ways to infer what is filtered.

**Separate indexes** — the robust answer for genuine multi-tenancy. Route each tenant's
data to its own index at ingest, and grant index access per role. Slightly more work up
front; far more defensible.

When asked for row-level security, recommend separate indexes and explain why
`srchFilter` is weaker. This is a case where the easy answer and the correct answer
differ.

## Resource limits per role

These protect the platform from a single user, and they are underused:

| Setting | Effect |
|---|---|
| `srchJobsQuota` | Concurrent historical searches per user |
| `rtSrchJobsQuota` | Concurrent real-time searches per user |
| `cumulativeSrchJobsQuota` | Concurrent searches for the whole role |
| `srchMaxTime` | Maximum search runtime, seconds |
| `srchDiskQuota` | Disk for search artifacts, MB |
| `srchTimeWin` | Maximum time range, seconds (`-1` = unlimited) |

`srchTimeWin` deserves attention on large platforms: it stops an analyst running an
all-time search across every index, which is the classic accidental denial of service.
Set it generously (a few weeks) rather than not at all.

Real-time searches consume a search slot permanently. `rtSrchJobsQuota = 0` for most
roles is a defensible default; grant real-time deliberately.

## Capabilities worth guarding

Some capabilities are far more consequential than their names suggest:

| Capability | Why it matters |
|---|---|
| `admin_all_objects` | Bypasses all knowledge object permissions |
| `delete_by_keyword` | Allows `| delete` — hides data from all searches |
| `list_storage_passwords` | Reads stored credentials, including TA account secrets |
| `edit_user` | Can change other users, including granting roles |
| `run_script` / `edit_scripted` | Arbitrary code execution on the Splunk host |
| `edit_search_server` | Changes distributed search configuration |
| `rest_apps_management` | Can install and modify apps |

`list_storage_passwords` is the one most often granted carelessly. Any TA storing an API
key or service account password exposes it to anyone with that capability — see
`splunk-ucc-framework` for how UCC stores credentials.

`run_script` on a search head is effectively shell access to the server.

## LDAP

```ini
# authentication.conf
[authentication]
authType = LDAP
authSettings = corp_ldap

[corp_ldap]
host = ldap.example.com
port = 636
SSLEnabled = 1
bindDN = CN=splunk_svc,OU=Service,DC=example,DC=com
bindDNpassword = <encrypted at rest by Splunk>
userBaseDN = OU=Users,DC=example,DC=com
userNameAttribute = sAMAccountName
realNameAttribute = displayName
groupBaseDN = OU=Groups,DC=example,DC=com
groupMemberAttribute = member
groupNameAttribute = cn
nestedGroups = 1

[roleMap_corp_ldap]
admin = Splunk-Admins
soc_analyst = SOC-Team;SOC-Oncall
user = Splunk-Users
```

Points that cause failures:

- **`nestedGroups = 1`** is needed when users are members of groups that are members of
  the mapped group — very common in Active Directory, and a frequent cause of "the user
  is in the group but gets no role".
- **Group mapping is by group name**, semicolon-separated for several groups per role.
- **A user in no mapped group gets no access at all**, even if authentication succeeds.
- **Test before switching over**: Settings → Authentication → LDAP → "Map groups", and
  the reload endpoint rather than a restart.
- **Keep a local admin account** working. Locking yourself out because the LDAP bind
  account expired is a genuine and recoverable-only-by-CLI situation.

## SAML

Used for SSO with an external IdP (Okta, Azure AD, ADFS, Ping).

```ini
[authentication]
authType = SAML
authSettings = saml_idp

[saml_idp]
entityId = splunk-prod
idpSSOUrl = https://idp.example.com/sso/saml
idpCertPath = /opt/splunk/etc/auth/idp.pem
signAuthnRequest = true
signedAssertion = true
attributeQuerySoapPassword = <...>

[roleMap_SAML]
admin = Splunk-Admins
soc_analyst = SOC-Team
```

Operational realities:

- **Role attribute mapping** depends on the IdP sending the group/role attribute. If it
  does not, everyone lands with no role. Confirm the attribute name with whoever runs
  the IdP.
- **Certificate expiry breaks login for everyone, at once.** Track the IdP certificate
  expiry date somewhere that alerts before it happens — this is a foreseeable total
  outage and it happens regularly.
- **Keep a local fallback admin.** SAML misconfiguration locks out the UI entirely;
  recovery is via `$SPLUNK_HOME/etc/system/local/authentication.conf` on disk and a
  restart.

## Knowledge object permissions

Separate from roles. Each saved search, dashboard, lookup or macro has:

- **Owner**
- **Sharing**: Private / App / Global
- **Read and write** per role

Stored in `.meta` files:

```ini
# metadata/local.meta
[savedsearches/Failed%20Auth%20Detection]
access = read : [ soc_analyst, admin ], write : [ admin ]
owner = admin
export = system
```

`export = system` means global. Note that object names in `.meta` are URL-encoded —
spaces become `%20`, which makes these files awkward to edit by hand. Prefer the UI or
the REST API.

The common support case: a user created a dashboard, it works for them, nobody else can
see it. It is Private. The fix is sharing, not permissions on the underlying data.

## Auditing access

Who is searching what:

```spl
index=_audit action=search info=completed earliest=-7d@d
| stats count, sum(total_run_time) AS total_time, dc(search) AS distinct_searches BY user
| sort - count
```

Configuration changes:

```spl
index=_audit action=edit_* OR action=delete_* earliest=-30d@d
| table _time, user, action, object, info
| sort - _time
```

Failed logins:

```spl
index=_audit action=login attempt earliest=-24h@h info=failed
| stats count BY user, src
| where count > 5
```

Effective role assignments right now:

```spl
| rest /services/authentication/users
| table title, roles, type, defaultApp
| sort title
```

That last one is worth running when taking over a platform. It surfaces the accounts
nobody remembers creating, the service accounts with `admin`, and the roles that were
granted for a project three years ago.
