# REST Handlers & globalConfig Entity — UCC Framework

## Entity field types

| type | Usage |
|------|-------|
| `text` | Free text input |
| `password` | Masked, encrypted in storage |
| `singleSelect` | Dropdown (static options or dynamic endpoint) |
| `multipleSelect` | Multi-select (stored as comma-separated) |
| `checkbox` | Boolean |
| `radio` | Radio buttons |
| `placeholder` | Display-only label |
| `oauth` | OAuth / Basic auth block (see oauth-auth.md) |

## Common entity properties

```json
{
  "field": "api_url",
  "label": "API URL",
  "type": "text",
  "required": true,
  "defaultValue": "https://api.example.com",
  "help": "URL of the API endpoint.",
  "encrypted": false,
  "options": {
    "disableonEdit": false,
    "enable": true
  },
  "validators": [ ... ]
}
```

## Validators

```json
// String length
{"type": "string", "minLength": 1, "maxLength": 200, "errorMsg": "..."}

// Regex
{"type": "regex", "pattern": "^https?://.*", "errorMsg": "Must be a valid URL."}

// Number range
{"type": "number", "range": [1, 65535], "errorMsg": "Port must be 1-65535."}

// URL
{"type": "url", "errorMsg": "Must be a valid URL."}

// Email
{"type": "email", "errorMsg": "Must be a valid email address."}

// Date
{"type": "date", "errorMsg": "Must be a valid date."}
```

## singleSelect with dynamic options (from Splunk REST API)

```json
{
  "field": "account",
  "label": "Account",
  "type": "singleSelect",
  "required": true,
  "options": {
    "referenceName": "account"   // references a tab named "account" in configuration
  }
}
```

Or from a raw endpoint:
```json
"options": {
  "endpointUrl": "data/indexes",
  "denyList": "^_.*$",
  "labelField": "title",
  "valueField": "title"
}
```

## Custom REST Handler

Use when you need custom validation/logic on CRUD operations.

### In globalConfig.json (service level):
```json
"services": [{
  "name": "my_input",
  "restHandlerModule": "my_rest_handler",
  "restHandlerClass": "MyRestHandler",
  "entity": [ ... ]
}]
```

### package/bin/my_rest_handler.py:
```python
from splunktaucclib.rest_handler.admin_external import AdminExternalHandler
from splunktaucclib.rest_handler import util

class MyRestHandler(AdminExternalHandler):
    def __init__(self, *args, **kwargs):
        AdminExternalHandler.__init__(self, *args, **kwargs)

    def handleCreate(self, confInfo):
        # Custom logic before create
        self._validate_custom_fields()
        AdminExternalHandler.handleCreate(self, confInfo)

    def handleEdit(self, confInfo):
        AdminExternalHandler.handleEdit(self, confInfo)

    def handleList(self, confInfo):
        AdminExternalHandler.handleList(self, confInfo)

    def handleDelete(self, confInfo):
        AdminExternalHandler.handleDelete(self, confInfo)

    def _validate_custom_fields(self):
        if "required_field" not in self.payload:
            raise Exception("required_field is mandatory.")
```

> ⚠️ Do NOT use `restHandlerName` together with `restHandlerModule`/`restHandlerClass` — pick one approach.

## Save Validator (UI-side validation)

Runs in the browser before submitting the form:

```json
"services": [{
  "name": "my_input",
  "options": {
    "saveValidator": "function(formData) { if (!formData.api_url) return 'API URL is required.'; return true; }"
  }
}]
```

## Groups feature (form sections)

```json
"groups": [
  {
    "label": "Connection Settings",
    "fields": ["api_url", "port", "use_ssl"]
  },
  {
    "label": "Authentication",
    "fields": ["account"]
  }
]
```

## modifyFieldsOnValue (conditional field display)

Show/hide fields based on another field's value:

```json
{
  "field": "auth_type",
  "type": "singleSelect",
  "options": {
    "items": [
      {"label": "Basic", "value": "basic"},
      {"label": "Token", "value": "token"}
    ]
  },
  "modifyFieldsOnValue": [
    {
      "fieldValue": "basic",
      "fieldsToModify": [
        {"fieldId": "username", "display": true},
        {"fieldId": "password", "display": true},
        {"fieldId": "api_token", "display": false}
      ]
    },
    {
      "fieldValue": "token",
      "fieldsToModify": [
        {"fieldId": "username", "display": false},
        {"fieldId": "password", "display": false},
        {"fieldId": "api_token", "display": true}
      ]
    }
  ]
}
```
