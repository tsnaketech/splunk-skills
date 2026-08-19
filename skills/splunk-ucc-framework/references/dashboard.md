# Monitoring dashboard — UCC Framework

## Overview

The dashboard is generated automatically by `ucc-gen init`. It is built on Splunk's
**Unified Dashboard Framework (UDF)** and displays:

- Events ingested per sourcetype
- TA errors (connection, config, permissions, auth)
- Resource consumption (CPU, memory)
- TA version

> ⚠️ Since UCC 5.49.0, `solnlib >= 5.2.0` is required for the dashboard queries.

---

## Enabling structured logging (required for the dashboard)

```python
import import_declare_test
from solnlib import log

# In your modular input or alert action
logger = log.Logs().get_logger("my_input")

# Use events_ingested to feed the dashboard metrics
from solnlib.log import events_ingested

events_ingested(
    logger,
    input_name="my_input://my_config",
    sourcetype="my:sourcetype",
    count=len(events),
    index="main",
    account="my_account",
    host="myhost.example.com"
)
```

This function emits a metrics event in the format the dashboard expects.

---

## Dashboard structure in globalConfig.json

The dashboard is optional — remove the `dashboard` key to disable it.

```json
{
  "meta": { ... },
  "pages": {
    "inputs": { ... },
    "configuration": { ... }
  }
}
```

The dashboard is generated automatically into `output/appserver/static/js/build/`.

---

## Custom dashboard (custom_dashboard.json)

To add your own panels, create `package/appserver/static/js/build/custom_dashboard.json`:

```json
{
  "visualizations": {
    "custom_my_metric_label": {
      "type": "splunk.markdown",
      "options": {
        "markdown": "# My Custom Metric",
        "fontSize": "large"
      }
    },
    "custom_my_metric_chart": {
      "type": "splunk.line",
      "options": {
        "xAxisVisibility": "hide",
        "seriesColors": ["#A870EF"],
        "yAxisTitleText": "Events"
      },
      "dataSources": {
        "primary": "custom_my_metric_ds"
      }
    }
  },
  "dataSources": {
    "custom_my_metric_ds": {
      "type": "ds.search",
      "options": {
        "query": "index=_internal source=*ta_my_addon* | timechart count by sourcetype"
      }
    }
  },
  "layout": {
    "type": "absolute",
    "options": {"display": "auto"},
    "structure": [
      {
        "item": "custom_my_metric_label",
        "position": {"x": 0, "y": 0, "w": 600, "h": 50}
      },
      {
        "item": "custom_my_metric_chart",
        "position": {"x": 0, "y": 50, "w": 600, "h": 300}
      }
    ]
  }
}
```

---

## Logging best practices avec solnlib

```python
from solnlib import log

class MyInput:
    def __init__(self, ta_name):
        # Initialise le logger avec rotation automatique des fichiers
        log.Logs.set_context(
            directory="/var/log/splunk",
            namespace=ta_name,
            root_logger_log_file=ta_name
        )
        self.logger = log.Logs().get_logger("my_input")

    def collect_events(self, helper, ew):
        try:
            self.logger.info("Starting data collection", extra={"input": helper.get_input_name()})
            # ... collect ...
            self.logger.info("Collection complete", extra={"events_count": 42})
        except Exception as e:
            self.logger.error(f"Collection failed: {e}", exc_info=True)
            raise
```

### Log levels mapped to Splunk levels

| solnlib | Splunk log level |
|---------|-----------------|
| `debug` | DEBUG |
| `info` | INFO |
| `warning` | WARN |
| `error` | ERROR |
| `critical` | CRITICAL |

Logs are written to `$SPLUNK_HOME/var/log/splunk/ta_my_addon_<input_name>.log`.

---

## Dashboard checklist

- [ ] `solnlib >= 5.2.0` in `requirements.txt`
- [ ] `events_ingested()` called after every collection batch
- [ ] The logger name matches the TA name (so the dashboard queries correlate)
- [ ] Test with a short time range first (the "all time" view can be empty at startup)
