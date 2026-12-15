#!/usr/bin/env python3
"""
Check a Dashboard Studio definition for the errors Studio reports late or not at all.

Accepts the JSON definition, the {"definition": ...} output of sxml2studio.py, or the
<dashboard version="2"> XML wrapper. Standard library only.

Usage:
    python3 studio_lint.py dashboard.json
    python3 studio_lint.py dashboard.xml --strict      # warnings also fail
    cat def.json | python3 studio_lint.py -

Checks:
    references   viz/input dataSources, ds.chain extend, layout items, tabs, globalInputs
    grid         items tile the canvas: no overlap, no hole, inside the width
    absolute     items inside the canvas
    names        datasource names allowed characters, unique (Smart Sources use them)
    tokens       $tokens$ used but never produced; smart-source tokens on unknown names
    visibility   show/hide conditions that do not exist
    json         CDATA payload parses; title present

Exit codes: 0 no errors, 1 errors (or warnings with --strict), 2 unreadable input.
"""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET

BUILTIN_TOKEN_PREFIXES = ("row.", "click.", "env:", "form.", "value", "name", "trellis.", "result.", "job.",
                          "earliest", "latest", "payload:", "eval:", "condition:", "default:")


def load(raw):
    raw = raw.strip()
    if raw.startswith("<"):
        root = ET.fromstring(raw.encode("utf-8"))
        if root.get("version") != "2":
            raise ValueError("XML is not a Studio dashboard (version=\"2\")")
        node = root.find("definition")
        if node is None or not (node.text or "").strip():
            raise ValueError("no <definition> in the Studio XML")
        return json.loads(node.text)
    doc = json.loads(raw)
    return doc.get("definition", doc) if isinstance(doc, dict) else doc


class Lint:
    def __init__(self, d):
        self.d = d
        self.errors, self.warnings = [], []

    def err(self, where, msg):
        self.errors.append(f"{where}: {msg}")

    def warn(self, where, msg):
        self.warnings.append(f"{where}: {msg}")

    def run(self):
        d = self.d
        if not isinstance(d, dict):
            self.err("definition", "not a JSON object")
            return
        if not d.get("title"):
            self.warn("definition", "no title")
        self.ds = d.get("dataSources") or {}
        self.viz = d.get("visualizations") or {}
        self.inp = d.get("inputs") or {}
        self.check_datasources()
        self.check_items()
        self.check_layout()
        self.check_tokens()

    # -- data sources ----------------------------------------------------

    def check_datasources(self):
        names = {}
        for key, ds in self.ds.items():
            where = f"dataSources.{key}"
            t = ds.get("type")
            if t not in ("ds.search", "ds.chain", "ds.savedSearch", "ds.test", "ds.splunk-observability"):
                self.warn(where, f"unusual type {t!r}")
            o = ds.get("options") or {}
            if t == "ds.search" and not o.get("query"):
                self.err(where, "ds.search without options.query")
            if t == "ds.chain":
                ext = o.get("extend")
                if ext not in self.ds:
                    self.err(where, f"extend points to missing data source {ext!r}")
                elif ext == key:
                    self.err(where, "extends itself")
                if "queryParameters" in o:
                    self.warn(where, "queryParameters on a ds.chain are ignored; the base search's apply")
            if t == "ds.savedSearch" and not o.get("ref"):
                self.err(where, "ds.savedSearch without options.ref")
            name = ds.get("name")
            if name:
                if not re.fullmatch(r"[A-Za-z0-9 _.\-]+", name) and o.get("enableSmartSources"):
                    self.warn(where, f"name {name!r} is used in Smart Source tokens ($name:result.x$) but "
                                     "contains characters other than letters, digits, space, - _ . ; "
                                     "rename it before referencing it")
                if name in names:
                    self.warn(where, f"name {name!r} also used by {names[name]}: Smart Source tokens are ambiguous")
                names[name] = key
        self.ds_names = set(names)
        # chain cycles
        for key in self.ds:
            seen, cur = set(), key
            while cur in self.ds and self.ds[cur].get("type") == "ds.chain":
                if cur in seen:
                    self.err(f"dataSources.{key}", "ds.chain cycle")
                    break
                seen.add(cur)
                cur = (self.ds[cur].get("options") or {}).get("extend")

    def check_items(self):
        for coll, label in ((self.viz, "visualizations"), (self.inp, "inputs")):
            for key, item in coll.items():
                where = f"{label}.{key}"
                if not item.get("type"):
                    self.err(where, "no type")
                for role, ref in (item.get("dataSources") or {}).items():
                    if ref not in self.ds:
                        self.err(where, f"dataSources.{role} points to missing data source {ref!r}")
                standard = item.get("type") in ("input.text", "input.dropdown", "input.multiselect",
                                                "input.timerange", "input.number", "input.checkbox",
                                                "input.radio", "input.toggleSwitch")
                if label == "inputs" and standard:
                    if not (item.get("options") or {}).get("token"):
                        self.err(where, "input without options.token")
                    if item.get("dataSources") and not item.get("encoding") \
                            and not isinstance((item.get("options") or {}).get("items"), str):
                        self.warn(where, "dynamic input without encoding or a DOS items expression: "
                                         "check it lists values; add encoding to name the label and value fields")
                    if item.get("token"):
                        self.err(where, "token must be inside options, not at the top level")
                    for it in (item.get("options") or {}).get("items") or []:
                        if isinstance(it, dict) and it.get("value") == "":
                            self.warn(where, "item with empty value: Studio drops it")
                vis = (item.get("containerOptions") or {}).get("visibility") or {}
                conds = ((self.d.get("expressions") or {}).get("conditions") or {})
                for k in ("showConditions", "hideConditions"):
                    for c in vis.get(k) or []:
                        if c not in conds:
                            self.err(where, f"{k} references missing condition {c!r} (use the conditions "
                                            "object key)")
                for h in item.get("eventHandlers") or []:
                    if not str(h.get("type", "")).startswith("drilldown."):
                        self.warn(where, f"event handler type {h.get('type')!r}")
                    if h.get("type") == "drilldown.linkToDashboard" and not (h.get("options") or {}).get("dashboard"):
                        self.err(where, "linkToDashboard without options.dashboard")

    # -- layout ----------------------------------------------------------

    def check_layout(self):
        lay = self.d.get("layout") or {}
        placed = set()
        if "layoutDefinitions" in lay:
            defs = lay.get("layoutDefinitions") or {}
            tabs = ((lay.get("tabs") or {}).get("items")) or []
            for t in tabs:
                if t.get("layoutId") not in defs:
                    self.err("layout.tabs", f"tab {t.get('label')!r} points to missing layout {t.get('layoutId')!r}")
            if len(defs) > 1 and not tabs:
                self.err("layout", "several layoutDefinitions but no tabs")
            for lid, ldef in defs.items():
                placed |= self.check_canvas(f"layout.layoutDefinitions.{lid}", ldef)
        elif "structure" in lay:
            placed |= self.check_canvas("layout", lay)
        else:
            self.err("layout", "no layoutDefinitions and no structure")
        for gi in lay.get("globalInputs") or []:
            if gi not in self.inp:
                self.err("layout.globalInputs", f"{gi!r} is not in inputs")
            placed.add(gi)
        for key in self.viz:
            if key not in placed:
                self.warn(f"visualizations.{key}", "defined but not placed in any layout")
        for key in self.inp:
            if key not in placed:
                self.warn(f"inputs.{key}", "defined but neither global nor placed in a layout")

    def check_canvas(self, where, ldef):
        ltype = ldef.get("type", "absolute")
        opts = ldef.get("options") or {}
        width = opts.get("width") or (1200 if ltype == "grid" else 1440)
        placed = set()
        rects = []
        for i, s in enumerate(ldef.get("structure") or []):
            item, p = s.get("item"), s.get("position") or {}
            w = f"{where}.structure[{i}] ({item})"
            if item not in self.viz and item not in self.inp:
                self.err(w, "item is not a visualization or input")
            placed.add(item)
            x, y, wd, ht = (p.get(k) for k in ("x", "y", "w", "h"))
            if None in (x, y, wd, ht):
                self.err(w, "position needs x, y, w, h")
                continue
            if wd <= 0 or ht <= 0:
                self.err(w, "non-positive size")
            if x < 0 or y < 0 or x + wd > width:
                self.err(w, f"outside the canvas (x={x}, w={wd}, canvas width={width})")
            rects.append((x, y, wd, ht, item))  # inputs placed on a grid occupy a cell too
        if ltype == "grid" and rects:
            self.check_tiling(where, rects, width)
        return placed

    def check_tiling(self, where, rects, width):
        # Overlaps
        for i in range(len(rects)):
            x1, y1, w1, h1, a = rects[i]
            for j in range(i + 1, len(rects)):
                x2, y2, w2, h2, b = rects[j]
                if x1 < x2 + w2 and x2 < x1 + w1 and y1 < y2 + h2 and y2 < y1 + h1:
                    self.err(where, f"grid items {a} and {b} overlap")
        # Holes: sweep each horizontal band between distinct y edges.
        ys = sorted({r[1] for r in rects} | {r[1] + r[3] for r in rects})
        bottom = max(r[1] + r[3] for r in rects)
        for top, nxt in zip(ys, ys[1:]):
            if top >= bottom:
                break
            spans = sorted((r[0], r[0] + r[2]) for r in rects if r[1] <= top < r[1] + r[3])
            cur = 0
            for a, b in spans:
                if a > cur:
                    self.warn(where, f"grid hole at y={top}..{nxt}, x={cur}..{a}: grid items should tile "
                                     f"0..{width}; depending on the version Studio stretches a neighbour or "
                                     "reports 'Viz panel incorrectly configured'")
                    break
                cur = max(cur, b)
            else:
                if cur < width:
                    self.warn(where, f"grid hole at y={top}..{nxt}, x={cur}..{width}: the row does not reach "
                                     f"the canvas width {width}")

    # -- tokens ----------------------------------------------------------

    def check_tokens(self):
        produced = set()
        for i in self.inp.values():
            t = (i.get("options") or {}).get("token")
            if t:
                produced.add(t)
        defaults = ((self.d.get("defaults") or {}).get("tokens") or {}).get("default") or {}
        produced |= set(defaults)
        for v in self.viz.values():
            for h in v.get("eventHandlers") or []:
                for t in (h.get("options") or {}).get("tokens") or []:
                    if isinstance(t, dict) and t.get("token"):
                        produced.add(t["token"])
        exprs = self.d.get("expressions") or {}
        evals = {e.get("name") for e in (exprs.get("eval") or {}).values() if isinstance(e, dict)}
        conds = {e.get("name") for e in (exprs.get("conditions") or {}).values() if isinstance(e, dict)}

        text = json.dumps({"dataSources": self.ds, "visualizations": self.viz, "inputs": self.inp,
                           "expressions": exprs})
        used = set(re.findall(r"\$([^$\s\"\\]+?)(?:\|[a-z]+)?\$", text))
        for tok in sorted(used):
            base = tok.split(".")[0] if "." in tok and not tok.startswith(("row.", "click.")) else tok
            if ":" in tok:
                ns, rest = tok.split(":", 1)
                if ns == "eval" and rest not in evals:
                    self.err("tokens", f"${tok}$ but no expressions.eval with name {rest!r}")
                elif ns == "condition" and rest not in conds:
                    self.err("tokens", f"${tok}$ but no expressions.conditions with name {rest!r}")
                elif ns not in ("eval", "condition", "env", "payload", "default") and ns not in self.ds_names:
                    self.warn("tokens", f"${tok}$: no data source is named {ns!r} (Smart Source tokens use the "
                                        "data source name, not its key)")
                elif ns in self.ds_names:
                    key = next(k for k, d in self.ds.items() if d.get("name") == ns)
                    if not (self.ds[key].get("options") or {}).get("enableSmartSources"):
                        self.warn("tokens", f"${tok}$: data source {ns!r} needs options.enableSmartSources")
                continue
            if tok.startswith(BUILTIN_TOKEN_PREFIXES) or base in produced or tok in produced:
                continue
            if tok.endswith((".earliest", ".latest")) and tok.rsplit(".", 1)[0] in produced:
                continue
            self.warn("tokens", f"${tok}$ is used but no input, default or drilldown sets it "
                                "(fine if it comes from the URL, e.g. ?form.{tok}=...)")


def main():
    ap = argparse.ArgumentParser(description="Lint a Dashboard Studio definition.")
    ap.add_argument("source", help="JSON or Studio XML file, or - for stdin")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("--quiet", action="store_true", help="print only the summary line")
    args = ap.parse_args()
    raw = sys.stdin.read() if args.source == "-" else open(args.source, encoding="utf-8").read()
    try:
        d = load(raw)
    except (ValueError, ET.ParseError) as e:
        print(json.dumps({"error": f"cannot read definition: {e}"}), file=sys.stderr)
        sys.exit(2)
    lint = Lint(d)
    lint.run()
    out = {"errors": lint.errors, "warnings": lint.warnings,
           "summary": {"errors": len(lint.errors), "warnings": len(lint.warnings)}}
    if args.quiet:
        out = out["summary"]
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
    sys.stdout.write("\n")
    sys.exit(1 if lint.errors or (args.strict and lint.warnings) else 0)


if __name__ == "__main__":
    main()
