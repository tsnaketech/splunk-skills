# Modular Inputs — UCC Framework

## globalConfig.json — inputs section

```json
"inputs": {
  "title": "Inputs",
  "description": "Manage your data inputs",
  "table": {
    "actions": ["edit", "delete", "clone", "enable"],
    "header": [
      {"label": "Name", "field": "name"},
      {"label": "Interval", "field": "interval"},
      {"label": "Index", "field": "index"},
      {"label": "Status", "field": "disabled"}
    ]
  },
  "services": [
    {
      "name": "my_input",
      "title": "My Input",
      "entity": [ ... ]
    }
  ]
}
```

## Standard entity fields (always include these)

```json
[
  {
    "field": "name",
    "label": "Name",
    "type": "text",
    "required": true,
    "validators": [
      {
        "type": "regex",
        "errorMsg": "Name must start with a letter, only alphanumerics and underscores allowed.",
        "pattern": "^[a-zA-Z]\\w*$"
      },
      {"type": "string", "minLength": 1, "maxLength": 100, "errorMsg": "Length: 1 to 100 chars."}
    ]
  },
  {
    "field": "interval",
    "label": "Interval",
    "type": "text",
    "required": true,
    "help": "Time interval in seconds, or a cron expression.",
    "validators": [{"type": "regex", "pattern": "^\\d+$|^(\\d+ ){4}\\d+$", "errorMsg": "Invalid interval."}]
  },
  {
    "field": "index",
    "label": "Index",
    "type": "singleSelect",
    "defaultValue": "default",
    "options": {
      "endpointUrl": "data/indexes",
      "denyList": "^_.*$",
      "createSearchChoice": true
    },
    "required": true
  }
]
```

## Python handler (bin/my_input.py)

UCC generates a stub — copy it to `package/bin/` and implement `validate_input` and `collect_events`:

```python
import import_declare_test  # always first — sets up lib/ path
from splunktaucclib.data_collection.ta_data_collector import TaInputDataCollector
from splunktaucclib.data_collection.ta_data_client import TaDataClient
from solnlib import conf_manager, log

class MyInput(TaDataClient):
    def __init__(self, ta_name, input_name, input_item, checkpoint_dir):
        super().__init__(ta_name, input_name, input_item, checkpoint_dir)
    
    def validate_input(self, definition):
        """Validate input parameters — raise ValueError on bad config."""
        pass

    def collect_events(self, helper, ew):
        """
        helper   — access to config, credentials, proxy, logging
        ew       — EventWriter to write events
        """
        # Get config value
        url = helper.get_arg("api_url")
        
        # Get account credentials (from Configuration > Account tab)
        account = helper.get_arg("account")
        
        # Write an event
        event = helper.new_event(
            data='{"key": "value"}',
            time=None,          # None = now
            host=None,
            index=helper.get_output_index(),
            source=helper.get_input_type(),
            sourcetype="my:sourcetype",
            done=True,
            unbroken=True
        )
        ew.write_event(event)

if __name__ == "__main__":
    TaInputDataCollector(MyInput).run(sys.argv)
```

## Helper methods cheat sheet

```python
helper.get_arg("field_name")          # get input config value
helper.get_global_setting("proxy_url") # global proxy config
helper.get_user_credential_by_username("account_name")  # get stored creds
helper.log_debug("message")           # solnlib log (debug/info/warning/error/critical)
helper.get_check_point("key")         # read checkpoint
helper.save_check_point("key", data)  # save checkpoint
helper.delete_check_point("key")      # delete checkpoint
```

## Pagination with a checkpoint (REST API pattern)

Complete pattern for collecting from a paginated API without re-collecting old events:

```python
def collect_events(self, helper, ew):
    input_name = helper.get_input_name()
    api_url = helper.get_arg("api_url")

    # Load the checkpoint (None on the first run)
    checkpoint_key = f"{input_name}_last_id"
    last_id = helper.get_check_point(checkpoint_key)
    helper.log_info(f"Resuming from checkpoint: last_id={last_id}")

    page = 1
    new_last_id = last_id

    while True:
        params = {"page": page, "page_size": 100}
        if last_id:
            params["since_id"] = last_id   # server-side filter

        response = requests.get(api_url, params=params, timeout=30)
        response.raise_for_status()
        items = response.json().get("items", [])

        if not items:
            break   # no more data

        for item in items:
            event = helper.new_event(
                data=json.dumps(item),
                index=helper.get_output_index(),
                sourcetype="my:sourcetype",
            )
            ew.write_event(event)

            # Remember the highest ID seen
            if new_last_id is None or item["id"] > new_last_id:
                new_last_id = item["id"]

        if len(items) < 100:
            break   # last page
        page += 1

    # Save the checkpoint only if data was actually collected
    if new_last_id and new_last_id != last_id:
        helper.save_check_point(checkpoint_key, new_last_id)
        helper.log_info(f"Checkpoint updated: last_id={new_last_id}")
```

> 💡 Prefixing the checkpoint key with `input_name` gives each input instance its own
> independent checkpoint (in case the user creates several inputs of the same type).

---

## Multiple services (tabs UI)

Use `inputs.tabs` when you have multiple input types:

```json
"inputs": {
  "title": "Inputs",
  "table": { ... },
  "services": [
    {"name": "api_input", "title": "API Input", "entity": [...]},
    {"name": "file_input", "title": "File Input", "entity": [...]}
  ]
}
```

A dropdown appears automatically when more than one service is defined.

## inputHelperModule

For advanced use cases, add a helper module instead of the main class:

```json
"services": [{
  "name": "my_input",
  "inputHelperModule": "my_input_helper",
  ...
}]
```

Then create `package/bin/my_input_helper.py` with `validate_input(helper, definition)` and `collect_events(helper, ew)`.
