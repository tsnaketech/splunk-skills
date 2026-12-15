# App setup pages

## How Splunk decides to show it

`default/app.conf`:

```ini
[install]
is_configured = 0          # first launch of the app redirects to the setup view

[ui]
setup_view = setup         # default/data/ui/views/setup.xml; also the "Set up" link in Manage Apps

[triggers]
reload.my_app_settings = simple   # writing my_app_settings.conf needs no restart
```

The page sets `is_configured = 1` (POST `configs/conf-app/install`) once saved, so later
launches open the app normally. Reopening Set up from Manage Apps must still save:
never short-circuit on `is_configured`.

`setup_page.py` writes a Simple XML view that loads a script. Simple XML is deprecated
for new dashboards but remains the supported container for an app's own JS pages; for
a React page use splunk-ui and point `setup_view` at that view instead.

## REST endpoints (all relative to `/servicesNS/nobody/<app>/`)

| Purpose | Call |
|---|---|
| Read a settings stanza | `GET configs/conf-<file>/<stanza>` |
| Update it | `POST configs/conf-<file>/<stanza>` with `key=value` |
| Create it (404 above) | `POST configs/conf-<file>` with `name=<stanza>` + keys |
| Store a new secret | `POST storage/passwords` with `name`, `realm`, `password` |
| Update a secret | `POST storage/passwords/<realm>:<name>:` with `password` (URL-encode the id) |
| Mark configured | `POST configs/conf-app/install` with `is_configured=1` |
| Reload the app | `GET apps/local/<app>/_reload` |

Owner `nobody` + app context writes to `etc/apps/<app>/local/`, i.e. app-level settings
shared by all users, which is what a setup page wants. A user-context path
(`servicesNS/<user>/...`) would write private copies that other users and scheduled
searches never see.

The storage/passwords id is `<realm>:<name>:` — the trailing colon is part of it.
Realms and names containing `:` must be escaped; the generator forbids `:` instead.
Creating an id that exists returns 409: update first, create on 404 (as the generated
JS does), so a second run does not fail or duplicate.

## Who can do what

- Saving needs `admin_all_objects` for `configs/conf-*` and, for secrets,
  `list_storage_passwords` plus write access to the app. In practice the page is for
  `admin` / `sc_admin`; the generated default.meta restricts the view to those roles.
- **Anyone with `list_storage_passwords` can read every stored secret in clear text**
  through the REST API, in any app they can read. Do not grant it to roles that only
  need to use the app. Restrict the secret objects further with an ACL if needed
  (`POST storage/passwords/<id>/acl` with `sharing=app`, `perms.read=admin,sc_admin`).

## Reading the values from Python (modular input, custom command, REST handler)

```python
import splunklib.client as client

def load_settings(session_key, app="my_app"):
    svc = client.connect(token=session_key, owner="nobody", app=app)
    stanza = svc.confs["my_app_settings"]["general"]
    url = stanza.content.get("api_url", "")
    if not url.startswith("https://"):
        raise ValueError("api_url must be https")        # re-validate: the page is not a gate
    secret = None
    for cred in svc.storage_passwords:
        if cred.realm == app and cred.username == "api_key":
            secret = cred.clear_password
            break
    if secret is None:
        raise RuntimeError("API key not configured: open the app's Set up page")
    return url, secret
```

Use the session key Splunk passes to the script (`input` XML for modular inputs, the
`session_key` of a custom command or handler). Never log `secret`, and never put it in
an exception message.

## Upgrades

- The app's `local/` (where the page wrote) survives an upgrade; `default/` is replaced.
  Renaming a key or stanza therefore needs migration code, or the old value is ignored.
- `is_configured` stays `1` across upgrades. If a new version needs a new required
  setting, detect its absence where it is used and point the user to Set up.
- Changing `realm` orphans every stored secret.

## Splunk Cloud

- `setup.xml` is refused; a setup view is the supported form.
- Apps are installed by the platform team or through self-service app install after
  vetting: run AppInspect with `--included-tags cloud` first.
- The administrator role is `sc_admin`, not `admin`: list both in default.meta.
- Outbound connections from the search head may be restricted; an API URL entered in the
  setup page may need an allow-list change on the Cloud side.

## Manual test checklist

1. Fresh install: opening the app goes to the setup page.
2. Required fields empty → errors shown, nothing saved.
3. Save → settings in `local/<file>.conf`, secret in `local/passwords.conf` (encrypted),
   `is_configured = 1`, redirect to the app.
4. Reopen Set up: non-secret values prefilled, secret field empty; change one value and
   save without retyping the secret → the secret is kept.
5. Browser dev tools: no secret in the console, network URLs or page source.
6. A non-admin user cannot open the setup view and cannot read the secret.
