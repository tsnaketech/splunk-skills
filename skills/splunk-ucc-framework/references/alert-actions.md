# Alert Actions — UCC Framework

## globalConfig.json — alert actions section

Alert actions are defined at the top level (not inside `pages`):

```json
{
  "meta": { ... },
  "pages": { ... },
  "alerts": [
    {
      "name": "my_alert_action",
      "label": "My Alert Action",
      "description": "Send alert data to external system.",
      "iconFileName": "appIcon.png",
      "activeResponse": { ... },   // optional — for Adaptive Response
      "entity": [
        {
          "field": "target_url",
          "label": "Target URL",
          "type": "text",
          "required": true,
          "help": "URL to send the alert to."
        },
        {
          "field": "token",
          "label": "Auth Token",
          "type": "password",
          "required": true,
          "encrypted": true
        }
      ]
    }
  ]
}
```

---

## Python alert action script (bin/my_alert_action.py)

```python
import sys
import json
import import_declare_test

from splunktaucclib.alert_actions_base import ModularAlertBase
from solnlib import log

class MyAlertAction(ModularAlertBase):
    def __init__(self, ta_name, alert_name):
        super().__init__(ta_name, alert_name)

    def process_event(self, *args, **kwargs):
        """Called once per alert trigger. Return 0 on success, non-zero on failure."""
        status = 0
        try:
            # Get action parameters from alert config
            target_url = self.get_param("target_url")
            token = self.get_param("token")
            
            # Get search results (the triggering events)
            events = self.get_events()
            
            # Your logic here
            self._send_to_target(target_url, token, events)
            
        except Exception as e:
            self.log_error(f"Alert action failed: {e}")
            status = 1
        
        return status

    def _send_to_target(self, url, token, events):
        import requests
        headers = {"Authorization": f"Bearer {token}"}
        payload = {"events": events}
        resp = requests.post(url, json=payload, headers=headers, timeout=30)
        resp.raise_for_status()

if __name__ == "__main__":
    exit_code = MyAlertAction("ta_my_addon", "my_alert_action").run(sys.argv)
    sys.exit(exit_code)
```

---

## Helper methods in ModularAlertBase

```python
self.get_param("field_name")       # alert action parameter
self.get_events()                  # list of triggering event dicts
self.log_debug("msg")
self.log_info("msg")
self.log_warning("msg")
self.log_error("msg")
self.get_session_key()             # Splunk session key
self.get_user()                    # user who triggered the alert
```

---

## Adaptive Response (AR)

Enables the alert action in Splunk ES (Enterprise Security) notable event workflows.

```json
"activeResponse": {
  "task": ["Create Ticket", "Update Ticket"],
  "supportsAdhoc": true,
  "subject": ["endpoint"],
  "category": ["Information Conveyance"],
  "technology": [
    {"version": ["1.0.0"], "product": "MyProduct", "vendor": "MyVendor"}
  ],
  "drilldownSearch": "| search index=main sourcetype=my:sourcetype"
}
```

Required fields for AR:
- `task` — list of action task types
- `supportsAdhoc` — whether action can be triggered manually from notable events
- `subject` — list of subjects the action applies to
- `category` — workflow category
- `technology` — list of target technologies

---

## Testing alert actions locally

```bash
# Simulate an alert trigger with a test payload
echo '{"configuration": {"target_url": "http://localhost:8080", "token": "test"}, "result": {"_raw": "test event"}}' \
  | python bin/my_alert_action.py --execute
```

---

## Generated files (don't edit)

After `ucc-gen build`, alert actions generate:
- `output/default/alert_actions.conf` — action registration
- `output/default/searchbnf.conf` — if custom search command
- `output/appserver/static/js/build/` — React UI for alert action configuration
