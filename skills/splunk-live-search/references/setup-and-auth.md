# Setup, authentication and connection errors

## The env file

```
# ~/.splunk/lab.env   (chmod 600)
SPLUNK_URL=https://splunk-sh01.example.com:8089
SPLUNK_TOKEN=eyJraWQiOi...
SPLUNK_VERIFY_TLS=/etc/ssl/certs/splunk-ca.pem
SPLUNK_APP=search
```

- Variables already set in the environment win over the file, so one file can hold the
  defaults and a variable can override one value for a single run.
- The client warns when the file is readable by group or others. It never prints the
  token or the password, including in error messages.
- One file per environment (`lab.env`, `prod.env`) makes the target explicit in every
  command, which matters when the same SPL is run against two platforms.

Point `SPLUNK_URL` at a **search head**, not an indexer or the cluster manager. Searches
dispatched on an indexer only see that indexer's local buckets and return a fraction of
the data with no warning.

## Token or password

Prefer a token:

- Created in Splunk Web under Settings > Tokens, for a dedicated user. Creating tokens
  needs the `edit_tokens_own` (own tokens) or `edit_tokens_all` capability, and token
  authentication must be enabled on that page — if tokens are rejected with 401 while
  the same user can log in, check that first.
- Revocable without changing anyone's password, and can be given an expiry.
- The search sees exactly what the token's user sees. That is the point: give the user
  a role limited to the indexes the work needs.

`SPLUNK_USERNAME` + `SPLUNK_PASSWORD` uses HTTP Basic authentication on every request.
It works, but the password sits in a file, and an SSO/SAML-only account has no local
password to use — a token is the only option there.

## What each command needs

| Command | Requirement |
|---|---|
| `check` | Any authenticated user |
| `parse` | The `search` capability |
| `search` | The `search` capability; data limited by the role's allowed indexes |
| `rest` | Read permission on the objects; some endpoints need admin capabilities (403) |

Index visibility is the most common source of wrong conclusions:

- A role only searches the indexes in its `srchIndexesAllowed` (Settings > Roles >
  Indexes). Searching a forbidden index returns **zero results without an error**.
- A search without `index=` uses the role's *default* indexes (`srchIndexesDefault`),
  often just `main`. Always write `index=`.
- `check` lists the roles; `rest /services/authorization/roles/<role> --fields
  srchIndexesAllowed,srchIndexesDefault,imported_roles` shows what they allow (imported
  roles add to it).

## App context

Macros, eventtypes, tags, field extractions, lookups and calculated fields resolve in
the app the search runs in, plus whatever other apps export globally. The same SPL can
return different fields — or fail on an unknown macro — depending on `--app`. When a
search works in the user's Splunk Web but not through the client, run it with the
`--app` of the dashboard or app the user was in.

## Splunk Cloud

- The REST API is on `https://<stack>.splunkcloud.com:8089`, and it is **closed by
  default**: the client's public IP must be added to the stack's search-api IP allowlist
  (an admin does this with the Admin Config Service, `acs`, or the Cloud console). A
  connection timeout from an unlisted IP looks exactly like a network outage.
- Tokens are the normal authentication method; SSO users have no usable password.
- Search limits (concurrency, result sizes) are set by the stack; a finalized or
  truncated job is more likely there than on a lab instance.

## TLS

- splunkd ships with a self-signed certificate. Against a default lab install,
  `SPLUNK_VERIFY_TLS=true` fails with `CERTIFICATE_VERIFY_FAILED`.
- Fix it properly with the CA file that signed the splunkd certificate
  (`SPLUNK_VERIFY_TLS=/path/to/ca.pem`). `false` disables verification and is acceptable
  only for a lab instance on a trusted network. Never suggest `false` for production.
- `hostname mismatch` means the certificate was issued for another name: use the name
  in the certificate in `SPLUNK_URL`, not the IP address.
- A corporate proxy: urllib honours `HTTPS_PROXY` and `NO_PROXY`. A proxy that inspects
  TLS needs its CA in `SPLUNK_VERIFY_TLS`.

## Exit codes and what to do

| Code | Meaning | Next step |
|---|---|---|
| 0 | Success | Read `messages` and `truncated` before using the numbers |
| 2 | Refused by the guard, or bad usage | Explain the refusal; do not reword to bypass it |
| 3 | 401 / 403, or no credentials | Ask the user to check the token or role; do not guess |
| 4 | Connection or TLS | Check URL, port 8089, allowlist, CA; it is not a credential problem |
| 5 | Splunk-side error (bad SPL, 404, failed job) | Read `detail`; fix the SPL with `parse` |
| 6 | Timeout | Narrow the window or reduce earlier in the SPL; do not just raise `--timeout` |

Errors are JSON on stderr: `{"error": ..., "exit_code": ..., "detail": [...]}`.
`detail` carries Splunk's own messages, which are usually the actual answer
(`Unknown search command 'xyz'`, `Error in 'SearchParser': ...`).
