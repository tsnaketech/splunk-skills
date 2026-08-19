---
name: splunk-ucc-framework
description: >
  Expert guide for developing Splunk Technology Add-ons (TAs) using the UCC Framework
  (Universal Configuration Console). Use this skill whenever the user mentions UCC, Splunk
  add-on development, TA development, globalConfig.json, modular inputs, REST handlers,
  splunktaucclib, solnlib, ucc-gen, Splunk OAuth in a TA, alert actions in Splunk, or
  packaging a Splunk add-on. Also trigger for any question about the structure, configuration,
  or debugging of a Splunk TA built with UCC, even if the user doesn't explicitly mention
  "UCC Framework".
---

# UCC Framework — Splunk TA Development

## What is UCC?

Universal Configuration Console (UCC) is the official Splunk framework for building
Technology Add-ons. It auto-generates UI, REST handlers, modular inputs, OAuth flows,
alert actions and a monitoring dashboard from a single `globalConfig.json` file.

**Key libraries:**
- `splunk-add-on-ucc-framework` — the CLI generator (`ucc-gen`)
- `solnlib` — helper library (logging, KV store, credential management)
- `splunktaucclib` — base classes for REST handlers and modular inputs

**Official docs:** https://splunk.github.io/addonfactory-ucc-generator/
**Example TA:** https://github.com/splunk/splunk-example-ta

---

## Project structure (after `ucc-gen build`)

```
my_addon/
├── package/                  ← source to edit
│   ├── bin/                  ← Python scripts (modular inputs, alert actions)
│   ├── default/              ← .conf files (inputs.conf, alert_actions.conf…)
│   └── README/               ← spec files
├── globalConfig.json         ← THE single source of truth
├── output/my_addon/          ← generated (never edit manually)
│   ├── appserver/            ← UI React components
│   ├── bin/                  ← generated REST handlers + your scripts
│   ├── lib/                  ← bundled Python dependencies
│   └── metadata/
└── additional_packaging.py   ← optional post-build hook
```

> ⚠️ Never edit files in `output/` — they are regenerated on each `ucc-gen build`.

---

## The 3 essential commands

```bash
# 1. Initialize a new TA (once)
ucc-gen init \
  --addon-name "ta_my_addon" \
  --addon-display-name "My Add-on for Splunk" \
  --addon-input-name my_input

# 2. Build (generates output/ from globalConfig.json + package/)
ucc-gen build --source package/ --ta-version 1.0.0

# 3. Package (.tar.gz ready for Splunkbase / manual install)
ucc-gen package --path output/
```

---

## globalConfig — JSON is the source of truth

`ucc-gen` accepts both `globalConfig.json` and `globalConfig.yaml`, but **YAML is not
a safe source format in practice**. Field reports: `ucc-gen` rewrites the YAML in place
during the build, and the resulting add-on is malformed and non-functional.

**Default to `globalConfig.json`.** It is what `ucc-gen init` generates, what the JSON
schema and IDE autocompletion target, and what every example in the official docs uses.
When a user reports strange build output or a broken add-on, check the config format
early — a YAML globalConfig is a prime suspect.

```json
// globalConfig.json
{
  "meta": {
    "name": "ta_my_addon",
    "displayName": "My Add-on",
    "version": "1.0.0",
    "restRoot": "ta_my_addon",
    "schemaVersion": "0.0.9"
  },
  "pages": {
    "configuration": {},
    "inputs": {}
  }
}
```

### If YAML authoring is wanted anyway

The reason to want YAML is real — comments and less noise matter on a large config.
The safe way to get it is to keep YAML as the authored source and **convert to JSON
before the build**, so `ucc-gen` only ever sees JSON:

```python
#!/usr/bin/env python3
"""Convert globalConfig.yaml -> globalConfig.json. Run before every ucc-gen build."""
import json
import sys
from pathlib import Path

import yaml   # pip install pyyaml

src = Path("globalConfig.yaml")
dst = Path("globalConfig.json")

if not src.exists():
    sys.exit(f"{src} not found")

with src.open(encoding="utf-8") as f:
    config = yaml.safe_load(f)

# Fail loudly rather than emitting a config that builds into a broken add-on
for key in ("meta", "pages"):
    if key not in config:
        sys.exit(f"Missing required top-level key: {key}")

with dst.open("w", encoding="utf-8") as f:
    json.dump(config, f, indent=4, ensure_ascii=False)
    f.write("\n")

print(f"{src} -> {dst} ({dst.stat().st_size} bytes)")
```

Wire it in ahead of the build so it can never be skipped:

```bash
python scripts/yaml_to_globalconfig.py && ucc-gen build --source package/ --ta-version 1.0.0
```

Two rules that make this work:

- **`globalConfig.json` becomes a build artifact, not a source file.** Add it to
  `.gitignore`. If it is committed and someone edits it directly, the YAML and the JSON
  drift apart silently and the next conversion wipes their change.
- **Never point `ucc-gen` at the YAML**, even though it accepts it. The whole purpose
  of the conversion is that the generator only sees JSON.

Comments (`#`) live in the YAML and are dropped by the conversion, which is expected —
they document the source, not the generated artifact.

The `pages` key has two top-level sections:
- `configuration` → tabs for accounts, proxy, logging, custom settings
- `inputs` → one or more modular input services

---

## Reference files (read when needed)

| Topic | File | When to read |
|---|---|---|
| Modular Inputs | `references/modular-inputs.md` | Creating/editing inputs, `services` config, Python handler |
| REST Handlers | `references/rest-handlers.md` | Custom REST handler, `globalConfig.json` entity/validators |
| OAuth & Auth | `references/oauth-auth.md` | OAuth2, Basic auth, credential encryption |
| Alert Actions | `references/alert-actions.md` | Alert action scripts, adaptive response |
| Dashboard | `references/dashboard.md` | Monitoring dashboard, solnlib logging |
| Hooks & Custom UI | `references/hooks-custom-ui.md` | Python hooks, custom JS controls/cells |
| Packaging & CI/CD | `references/packaging-cicd.md` | VS Code extension, GitHub Actions, ucc-gen options |

---

## Common pitfalls

1. **`restRoot` must match the TA name** — mismatch causes 404 on REST calls
2. **Never use spaces in `field` names** — use underscores only
3. **`encrypted: true` fields** — must be listed in `restmap.conf` `passSystemAuth` section
4. **Python version** — UCC requires Python 3.9+; Splunk Cloud uses Python 3.7 internally, test compatibility
5. **`ucc-gen build` wipes `output/`** — don't place custom files there
6. **`solnlib >= 5.2.0` required** since UCC 5.49.0 for dashboard queries
7. **Modular input class name** must match the filename in `bin/` (case-sensitive on Linux)
8. **`conf` key in services** — if omitted, defaults to the service `name`; set explicitly to avoid surprises
9. **YAML globalConfig** — accepted by `ucc-gen` but unreliable: it gets rewritten during the build and produces a broken add-on. Author in JSON, or generate the JSON from YAML before building (see above)
