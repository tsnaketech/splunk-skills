# OAuth & Authentication — UCC Framework

## Supported auth types

| type | Flow | Use case |
|------|------|----------|
| `basic` | username + password (+ optional extra fields) | API key, classic HTTP Basic |
| `oauth` | OAuth 2.0 Authorization Code (interactive, popup) | User-delegated access (Salesforce, Google…) |
| `oauth_client_credentials` | OAuth 2.0 Client Credentials (non-interactive) | Server-to-server (M2M) |
| Custom | Extendable | Any other scheme |

---

## Basic Authentication

```json
{
  "type": "oauth",
  "field": "oauth",
  "label": "Authentication",
  "options": {
    "auth_type": ["basic"],
    "basic": [
      {"field": "username", "label": "Username", "help": "API username."},
      {"field": "password", "label": "Password", "encrypted": true, "help": "API password."},
      {"field": "api_token", "label": "API Token", "encrypted": true, "required": false, "help": "Optional token."}
    ]
  }
}
```

> ⚠️ `username` and `password` are **mandatory** field names for basic auth — do not rename them.

---

## OAuth 2.0 — Authorization Code Flow (interactive)

```json
{
  "type": "oauth",
  "field": "oauth",
  "label": "Authentication",
  "options": {
    "auth_type": ["oauth"],
    "oauth": [
      {"field": "client_id",     "label": "Client ID",     "help": "OAuth app client ID."},
      {"field": "client_secret", "label": "Client Secret", "encrypted": true, "help": "OAuth app client secret."},
      {"field": "redirect_url",  "label": "Redirect URL",  "help": "Copy this URL into your app's redirect settings."},
      {"field": "endpoint",      "label": "Endpoint",      "help": "e.g. login.salesforce.com"},
      {"field": "scope",         "label": "Scope",         "required": false, "help": "Space-separated OAuth scopes."}
    ],
    "auth_code_endpoint": "/services/oauth2/authorize",
    "access_token_endpoint": "/services/oauth2/token",
    "oauth_popup_width": 800,
    "oauth_popup_height": 600,
    "oauth_timeout": 180,
    "oauth_state_enabled": false
  }
}
```

### Separate authorize/token endpoints:
```json
"oauth": [
  ...
  {"field": "endpoint_authorize", "label": "Auth Endpoint", "help": "e.g. login.example.com"},
  {"field": "endpoint_token",     "label": "Token Endpoint", "help": "e.g. api.example.com"}
]
```

---

## OAuth 2.0 — Client Credentials (non-interactive / M2M)

```json
{
  "type": "oauth",
  "field": "oauth",
  "label": "Authentication",
  "options": {
    "auth_type": ["oauth_client_credentials"],
    "oauth_client_credentials": [
      {"field": "client_id_oauth_credentials",       "label": "Client ID",       "help": "Client ID."},
      {"field": "client_secret_oauth_credentials",   "label": "Client Secret",   "encrypted": true, "help": "Client Secret."},
      {"field": "endpoint_token_oauth_credentials",  "label": "Token Endpoint",  "help": "e.g. https://api.example.com/oauth2/token"},
      {"field": "scope",                             "label": "Scope",           "required": false}
    ]
  }
}
```

---

## Mixed auth (Basic + OAuth in same account tab)

```json
"options": {
  "auth_type": ["basic", "oauth"],
  "auth_label": "Authentication Method",
  "oauth_type_labels": {
    "basic": "API Key / Password",
    "oauth": "OAuth 2.0"
  },
  "basic": [ ... ],
  "oauth": [ ... ]
}
```

---

## Accessing credentials in Python

```python
# In a modular input helper
from solnlib import conf_manager

def get_account_credentials(helper, account_name):
    """Retrieve stored OAuth/Basic credentials."""
    session_key = helper.context_meta["session_key"]
    ta_name = "ta_my_addon"
    
    cfm = conf_manager.ConfManager(
        session_key,
        ta_name,
        realm=f"__REST_CREDENTIAL__#{ta_name}#configs/conf-ta_my_addon_account"
    )
    account_conf = cfm.get_conf("ta_my_addon_account")
    account = account_conf.get(account_name)
    
    # For basic auth:
    username = account.get("username")
    password = account.get("password")   # decrypted automatically
    
    # For OAuth Authorization Code:
    access_token = account.get("access_token")
    
    return username, password
```

Or via the built-in helper shortcut:
```python
creds = helper.get_user_credential_by_username(account_name)
# creds = {"username": "...", "password": "..."}
```

---

## Token access — OAuth Client Credentials (M2M)

In the Client Credentials flow there is no `username`. The token is stored directly
on the account under the `access_token` key and refreshed automatically.

```python
import requests
from solnlib import conf_manager

def get_client_credentials_token(helper, account_name):
    """
    Retrieve a valid access_token for an oauth_client_credentials account.
    UCC/splunktaucclib handles the refresh automatically on expiry.
    """
    session_key = helper.context_meta["session_key"]
    ta_name = "ta_my_addon"

    cfm = conf_manager.ConfManager(
        session_key,
        ta_name,
        realm=f"__REST_CREDENTIAL__#{ta_name}#configs/conf-ta_my_addon_account"
    )
    account = cfm.get_conf("ta_my_addon_account").get(account_name)
    access_token = account.get("access_token")

    if not access_token:
        raise ValueError(f"No access_token found for account '{account_name}'. "
                         "Check that the account is properly configured.")
    return access_token


def collect_events(self, helper, ew):
    account_name = helper.get_arg("account")
    token = get_client_credentials_token(helper, account_name)
    
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get("https://api.example.com/data", headers=headers, timeout=30)
    response.raise_for_status()
    # ...
```

> ⚠️ If the token has expired and the automatic refresh fails (revoked token, changed
> secret), a `ValueError` is raised and shows up in the TA logs. The user then has to
> re-authenticate the account from the Configuration UI.

---

## Token refresh (OAuth)

UCC handles token refresh automatically via `splunktaucclib`. The `access_token` and
`refresh_token` are stored encrypted in the password store and refreshed transparently
when `access_token` expires (based on `expires_in`).

If you need manual refresh in Python:
```python
from splunktaucclib.rest_handler.account import Account

account = Account(session_key, ta_name, account_name)
access_token = account.get_oauth_token()  # auto-refreshes if needed
```
