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
