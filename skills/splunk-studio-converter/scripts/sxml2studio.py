#!/usr/bin/env python3
"""
Convert a classic Simple XML dashboard into a Dashboard Studio definition.

Deterministic, standard library only. It converts what has a reliable Studio
equivalent and lists everything else in a report instead of guessing:

    converted       mapped with the same behaviour
    approximated    mapped, but the result looks or behaves differently
    manual          not converted; needs a decision or hand-written Studio JSON
    info            harmless changes worth knowing about

Usage:
    python3 sxml2studio.py dashboard.xml                  # JSON: {"definition", "report"}
    python3 sxml2studio.py dashboard.xml --wrapper        # <dashboard version="2"> XML
    python3 sxml2studio.py dashboard.xml --out new.xml --report report.json
    cat dashboard.xml | python3 sxml2studio.py -

Options:
    --layout grid|absolute   (default grid)
    --width N                canvas width (default 1200, Studio's grid default)
    --theme light|dark       override the theme (default: the classic theme, else light)

Exit codes: 0 converted (read the report), 2 not convertible (already Studio,
not Simple XML, unresolved panel references), 1 unexpected error.
"""

import argparse
import html
import json
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser

VIZ_TAGS = ("chart", "table", "single", "event", "map", "html", "viz")
JOB_TOKENS = {
    "job.sid": "job.sid",
    "job.resultCount": "job.resultCount",
    "job.isDone": "job.done",
    "job.dispatchState": "job.status",
    "job.eventCount": None,
    "job.doneProgress": None,
}
DEFAULT_HEIGHT = {
    "single": 140, "chart": 300, "table": 300, "event": 400, "map": 400, "html": 160, "viz": 300,
}
CHART_TYPES = {
    "line": "splunk.line", "area": "splunk.area", "column": "splunk.column", "bar": "splunk.bar",
    "pie": "splunk.pie", "scatter": "splunk.scatter", "bubble": "splunk.bubble",
    "markerGauge": "splunk.markergauge", "fillerGauge": "splunk.fillergauge",
}


class Report:
    def __init__(self):
        self.items = {"converted": [], "approximated": [], "manual": [], "info": []}

    def add(self, kind, where, what, hint=None):
        entry = {"where": where, "what": what}
        if hint:
            entry["hint"] = hint
        self.items[kind].append(entry)

    def summary(self):
        return {k: len(v) for k, v in self.items.items()}


class NotConvertible(Exception):
    pass


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def text(el, tag=None, default=None):
    node = el.find(tag) if tag else el
    if node is None or node.text is None:
        return default
    return node.text.strip()


def options_of(el):
    return {o.get("name"): (o.text or "").strip() for o in el.findall("option") if o.get("name")}


def safe_id(raw, prefix, used):
    base = re.sub(r"[^A-Za-z0-9_]+", "_", raw or "").strip("_").lower()[:40] or "item"
    key = f"{prefix}_{base}"
    n = 2
    while key in used:
        key = f"{prefix}_{base}_{n}"
        n += 1
    used.add(key)
    return key


def safe_name(raw, used):
    """Datasource names allow letters, digits, spaces, dashes, underscores, periods."""
    base = re.sub(r"[^A-Za-z0-9 _.\-]+", " ", raw or "").strip()
    base = re.sub(r"\s+", " ", base)[:60] or "search"
    name, n = base, 2
    while name.lower() in used:
        name = f"{base} {n}"
        n += 1
    used.add(name.lower())
    return name


def px(value):
    if not value:
        return None
    m = re.match(r"^\s*(\d+)", value)
    return int(m.group(1)) if m else None


def tokens_in(s):
    return set(re.findall(r"\$([^$\s|]+)(?:\|[a-z]+)?\$", s or ""))


# ---------------------------------------------------------------------------
# HTML panel -> Markdown
# ---------------------------------------------------------------------------

class MarkdownMaker(HTMLParser):
    BLOCK = {"p", "div", "section", "article", "header", "footer", "table", "tr", "center", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.href, self.skip, self.lists, self.dropped = [], None, 0, [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ("script", "style", "iframe", "link", "form", "input", "button", "select"):
            self.dropped.add(tag)
            if tag in ("script", "style", "iframe", "select"):
                self.skip += 1
            return
        if self.skip:
            return
        if re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in ("strong", "b"):
            self.out.append("**")
        elif tag in ("em", "i"):
            self.out.append("_")
        elif tag == "code":
            self.out.append("`")
        elif tag == "pre":
            self.out.append("\n\n```\n")
        elif tag == "br":
            self.out.append("  \n")
        elif tag in ("ul", "ol"):
            self.lists.append(tag)
            self.out.append("\n")
        elif tag == "li":
            bullet = "1. " if self.lists and self.lists[-1] == "ol" else "- "
            self.out.append("\n" + "  " * max(len(self.lists) - 1, 0) + bullet)
        elif tag == "a":
            self.href = a.get("href")
            self.out.append("[")
        elif tag == "img":
            self.out.append(f"![{a.get('alt', '')}]({a.get('src', '')})")
        elif tag in ("td", "th"):
            self.out.append(" ")
        elif tag in self.BLOCK:
            self.out.append("\n\n")
        if tag not in ("h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "em", "i", "code", "pre", "br",
                       "ul", "ol", "li", "a", "img", "td", "th", "span", "p", "div") and tag not in self.BLOCK:
            self.dropped.add(tag)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "iframe", "select"):
            self.skip = max(self.skip - 1, 0)
            return
        if self.skip:
            return
        if tag in ("strong", "b"):
            self.out.append("**")
        elif tag in ("em", "i"):
            self.out.append("_")
        elif tag == "code":
            self.out.append("`")
        elif tag == "pre":
            self.out.append("\n```\n\n")
        elif tag in ("ul", "ol"):
            if self.lists:
                self.lists.pop()
            self.out.append("\n")
        elif tag == "a":
            self.out.append(f"]({self.href or ''})")
            self.href = None
        elif re.fullmatch(r"h[1-6]", tag) or tag in self.BLOCK:
            self.out.append("\n\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))

    def markdown(self):
        md = "".join(self.out)
        md = re.sub(r"[ \t]+\n", lambda m: "  \n" if m.group(0).startswith("  ") else "\n", md)
        md = re.sub(r"\n{3,}", "\n\n", md)
        return md.strip()


def html_to_markdown(el):
    inner = (el.text or "") + "".join(ET.tostring(c, encoding="unicode") for c in el)
    maker = MarkdownMaker()
    maker.feed(inner)
    maker.close()
    return maker.markdown(), maker.dropped


# ---------------------------------------------------------------------------
# Converter
# ---------------------------------------------------------------------------

class Converter:
    def __init__(self, root, layout="grid", width=1200, theme=None):
        self.root = root
        self.layout_type = layout
        self.width = width
        self.theme_override = theme
        self.r = Report()
        self.ids = set()
        self.ds_names = set()
        self.data_sources = {}
        self.visualizations = {}
        self.inputs = {}
        self.input_order = []
        self.conditions = {}
        self.default_tokens = {}
        self.search_ids = {}          # classic search id -> ds key
        self.search_elems = {}
        self.converting = set()
        self.token_rewrites = {}      # classic token -> Studio smart-source token
        self.global_time_token = None
        self.structure = []

    # -- entry ------------------------------------------------------------

    def run(self):
        root = self.root
        if root.tag not in ("dashboard", "form"):
            raise NotConvertible(f"root element is <{root.tag}>, not <dashboard> or <form>: not Simple XML")
        if root.get("version") == "2":
            raise NotConvertible("already a Dashboard Studio dashboard (version=\"2\"): nothing to convert")
        refs = [p.get("ref") for p in root.iter("panel") if p.get("ref")]
        if refs:
            raise NotConvertible(
                "prebuilt panel references must be resolved first (inline their XML): " + ", ".join(refs))

        title = text(root, "label", "") or ""
        description = text(root, "description", "") or ""
        for attr in ("script", "stylesheet"):
            if root.get(attr):
                self.r.add("manual", "dashboard", f"{attr}=\"{root.get(attr)}\" is not loaded by Studio",
                           "custom JavaScript/CSS has no Studio equivalent; rebuild the behaviour with "
                           "tokens, eventHandlers or a Studio custom visualization")
        if root.get("hideFilters") or root.get("hideChrome") or root.get("hideAppBar"):
            self.r.add("info", "dashboard", "display attributes (hideChrome/hideFilters/...) were dropped")

        self.convert_init(root.find("init"))
        self.convert_global_searches(root)
        fieldset = root.find("fieldset")
        if fieldset is not None:
            for inp in fieldset.findall("input"):
                self.convert_input(inp, "fieldset")
            for h in fieldset.findall("html"):
                self.r.add("manual", "fieldset", "<html> inside <fieldset> was dropped")
        self.convert_rows(root)
        self.apply_token_rewrites()

        definition = {"title": title, "description": description}
        definition["dataSources"] = self.data_sources
        definition["visualizations"] = self.visualizations
        definition["inputs"] = self.inputs
        defaults = {}
        if self.global_time_token:
            q = {"earliest": f"${self.global_time_token}.earliest$", "latest": f"${self.global_time_token}.latest$"}
            defaults["dataSources"] = {"ds.search": {"options": {"queryParameters": q}}}
        if self.default_tokens:
            defaults["tokens"] = {"default": {k: {"value": v} for k, v in self.default_tokens.items()}}
        if defaults:
            definition["defaults"] = defaults
        if self.conditions:
            definition["expressions"] = {"conditions": self.conditions}

        layout_opts = {}
        if fieldset is not None:
            submit = (fieldset.get("submitButton", "true").lower() != "false")
            autorun = (fieldset.get("autoRun", "false").lower() == "true")
            if submit:
                layout_opts["submitButton"] = True
                layout_opts["submitOnDashboardLoad"] = autorun
                self.r.add("info", "fieldset", "submit button kept"
                           + (" and searches run on load (autoRun)" if autorun else
                              "; classic autoRun=false: check whether searches should wait for Submit"))
        theme = self.theme_override or root.get("theme") or "light"
        if self.layout_type == "absolute":
            canvas = {"width": self.width, "height": max(self.current_y, 100)}
        else:
            canvas = {"width": self.width} if self.width != 1200 else {}
        definition["layout"] = {
            "globalInputs": self.input_order,
            "tabs": {"items": [{"layoutId": "layout_1", "label": "Overview"}]},
            "layoutDefinitions": {"layout_1": {"type": self.layout_type, "options": canvas,
                                               "structure": self.structure}},
        }
        if layout_opts:
            definition["layout"]["options"] = layout_opts
        self.report_time_ranges()
        return definition, theme

    # -- init and global searches ----------------------------------------

    def convert_init(self, init):
        if init is None:
            return
        for child in init:
            if child.tag == "set" and child.get("token"):
                val = (child.get("prefix", "") + (child.text or "") + child.get("suffix", ""))
                self.default_tokens[child.get("token")] = val
                self.r.add("converted", "init", f"token {child.get('token')} default")
            elif child.tag == "unset":
                self.r.add("info", "init", f"<unset token=\"{child.get('token')}\"> dropped (tokens start unset)")
            else:
                self.r.add("manual", "init", f"<{child.tag}> in <init> not converted",
                           "compute the value in SPL or as a Studio expression; see tokens-and-interactivity.md")

    def convert_global_searches(self, root):
        # Any <search id> can be a base for any other search, wherever it sits in the file:
        # register them all first, converting a base on demand when a chain needs it.
        self.search_elems = {s.get("id"): s for s in root.iter("search") if s.get("id")}
        self.converting = set()
        for sid, s in self.search_elems.items():
            self.convert_search(s, label=sid, where=f"search {sid}")
        for s in root.findall("search"):
            if not s.get("id"):
                self.convert_search(s, label="dashboard search", where="dashboard search")

    # -- searches ---------------------------------------------------------

    def legacy_postprocess(self, el, title, where):
        if not hasattr(self, "legacy_base"):
            self.legacy_base = self.convert_search(self.root, label="base search", where="searchTemplate",
                                                   legacy=True)
        if not self.legacy_base:
            return None
        key = safe_id(title or "post process", "ds", self.ids)
        self.data_sources[key] = {"type": "ds.chain", "name": safe_name(title or "post process", self.ds_names),
                                  "options": {"extend": self.legacy_base,
                                              "query": text(el, "searchPostProcess")}}
        self.r.add("converted", where, "searchPostProcess -> ds.chain on the dashboard searchTemplate")
        return key

    def convert_search(self, s, label, where, legacy=False):
        sid = None if legacy else s.get("id")
        if sid and sid in self.search_ids:
            return self.search_ids[sid]
        if sid in self.converting:
            self.r.add("manual", where, f"search '{sid}' is part of a base/chain cycle")
            return None
        if sid:
            self.converting.add(sid)
        try:
            key = self._convert_search(s, label, where)
        finally:
            self.converting.discard(sid)
        if sid and key:
            self.search_ids[sid] = key
        return key

    def _convert_search(self, s, label, where):
        query = text(s, "query") or text(s, "searchString") or text(s, "searchTemplate")
        saved = s.get("ref") or text(s, "searchName")
        base = s.get("base")
        earliest = text(s, "earliest") or text(s, "earliestTime")
        latest = text(s, "latest") or text(s, "latestTime")
        ds = {"options": {}}
        if saved:
            ds["type"] = "ds.savedSearch"
            ds["options"]["ref"] = saved
            if s.get("app"):
                ds["options"]["app"] = s.get("app")
            self.r.add("approximated", where, f"saved search reference '{saved}'",
                       "ds.savedSearch runs the report as the viewer; check its schedule/acceleration and "
                       "that the report is shared with the dashboard's app")
            if query:
                self.r.add("manual", where, "post-process <query> on a saved-search reference",
                           "add a ds.chain extending the ds.savedSearch with this SPL")
        elif base:
            parent = self.search_ids.get(base)
            if not parent and base in self.search_elems:
                parent = self.convert_search(self.search_elems[base], label=base, where=f"search {base}")
            if not parent:
                self.r.add("manual", where, f"base search '{base}' not found in this dashboard")
                return None
            if not query:
                return parent
            ds["type"] = "ds.chain"
            ds["options"]["extend"] = parent
            ds["options"]["query"] = query
        elif query:
            ds["type"] = "ds.search"
            ds["options"]["query"] = query
        else:
            self.r.add("manual", where, "<search> without query, ref or base")
            return None

        if (earliest or latest) and ds["type"] != "ds.chain":
            qp = {}
            if earliest:
                qp["earliest"] = earliest
            if latest:
                qp["latest"] = latest
            ds["options"]["queryParameters"] = qp
        refresh = text(s, "refresh")
        if refresh:
            ds["options"]["refresh"] = refresh if not refresh.isdigit() else f"{refresh}s"
            ds["options"]["refreshType"] = "delay" if text(s, "refreshType") == "delay" else "interval"
            self.r.add("converted", where, f"refresh every {refresh}")
        ratio = text(s, "sampleRatio")
        if ratio and ratio != "1":
            self.r.add("manual", where, f"sampleRatio {ratio} not converted",
                       "event sampling is not set on Studio data sources; drop it or sample in SPL")

        name = safe_name(s.get("id") or label, self.ds_names)
        ds["name"] = name
        key = safe_id(s.get("id") or label, "ds", self.ids)
        self.data_sources[key] = ds
        self.convert_search_handlers(s, key, name, where)
        return key

    def report_time_ranges(self):
        if self.global_time_token:
            return
        bare = [k for k, d in self.data_sources.items()
                if d["type"] == "ds.search" and "queryParameters" not in d["options"]
                and not re.search(r"\bearliest\s*=", d["options"].get("query", ""))]
        if bare:
            self.r.add("manual", "searches", f"{len(bare)} search(es) have no time range: "
                       + ", ".join(bare[:8]),
                       "classic ran them over the dashboard default; set queryParameters explicitly "
                       "(Studio applies its own default otherwise)")

    def convert_search_handlers(self, s, ds_key, ds_name, where):
        for handler in ("done", "progress", "preview", "finalized", "error", "fail", "cancelled"):
            h = s.find(handler)
            if h is None:
                continue
            simple = handler in ("done", "progress")
            for child in h:
                if simple and child.tag == "set" and child.get("token"):
                    value = (child.text or "").strip()
                    m = re.fullmatch(r"\$(result\.[\w.]+|job\.\w+)\$", value)
                    if m and (m.group(1).startswith("result.") or JOB_TOKENS.get(m.group(1))):
                        target = m.group(1) if m.group(1).startswith("result.") else JOB_TOKENS[m.group(1)]
                        self.token_rewrites[child.get("token")] = f"{ds_name}:{target}"
                        self.data_sources[ds_key]["options"]["enableSmartSources"] = True
                        self.r.add("converted", where,
                                   f"<{handler}> token {child.get('token')} -> ${ds_name}:{target}$")
                        continue
                self.r.add("manual", where, f"<{handler}><{child.tag}> not converted",
                           "only plain $result.x$ / $job.x$ pass-through tokens convert automatically; "
                           "see tokens-and-interactivity.md (search handlers)")
            if not simple:
                self.r.add("manual", where, f"<{handler}> handler has no Studio equivalent")

    # -- inputs -----------------------------------------------------------

    def convert_input(self, inp, where):
        itype = inp.get("type", "text")
        token = inp.get("token")
        label = text(inp, "label") or token or itype
        key = safe_id(token or label, "input", self.ids)
        loc = f"input {token or label}"
        studio = {"title": label, "options": {}}

        if itype == "time":
            studio["type"] = "input.timerange"
            if not token:
                token = "global_time"
                self.global_time_token = token
                self.r.add("converted", loc, "global time picker -> token global_time, applied to every "
                           "ds.search without its own time range")
            studio["options"]["token"] = token
            d = inp.find("default")
            if d is not None:
                e, l = text(d, "earliest") or text(d, "earliestTime"), text(d, "latest") or text(d, "latestTime")
                if e or l:
                    studio["options"]["defaultValue"] = f"{e or '0'},{l or 'now'}"
                elif text(d):
                    self.r.add("manual", loc, f"time default given as a preset name '{text(d)}'",
                               "set defaultValue to the preset's earliest,latest (e.g. -24h@h,now)")
            else:
                studio["options"]["defaultValue"] = "-24h@h,now"
                self.r.add("info", loc, "no default: Studio default -24h@h,now applied")
        else:
            if not token:
                self.r.add("manual", loc, "input without token skipped")
                return
            kinds = {"dropdown": "input.dropdown", "radio": "input.dropdown", "link": "input.dropdown",
                     "multiselect": "input.multiselect", "checkbox": "input.multiselect", "text": "input.text"}
            studio["type"] = kinds.get(itype, "input.text")
            if itype in ("link", "radio", "checkbox"):
                self.r.add("approximated", loc, f"{itype} input rendered as {studio['type']} "
                           "(Studio has no radio, link or checkbox input)")
            if text(inp, "selectFirstChoice") == "true" and itype in ("dropdown", "radio", "link"):
                studio["options"]["selectFirstChoice"] = True
            studio["options"]["token"] = token
            items = [{"label": (c.text or "").strip(), "value": c.get("value", "")} for c in inp.findall("choice")]
            if items:
                studio["options"]["items"] = items
                if any(i["value"] == "" for i in items):
                    self.r.add("manual", loc, "a choice has an empty value",
                               "Studio drops empty-value items; use a sentinel such as 'none' and adapt "
                               "the SPL and any visibility condition")
            default = text(inp, "default") or text(inp, "initialValue")
            if default is not None:
                if itype in ("multiselect", "checkbox"):
                    delim = inp.findtext("delimiter") or ","
                    parts = [p.strip() for p in default.split(",")] if "," in default else [default]
                    studio["options"]["defaultValue"] = parts if delim else default
                else:
                    studio["options"]["defaultValue"] = default
            search = inp.find("search")
            if search is not None:
                ds_key = self.convert_search(search, label=f"{label} values", where=loc)
                if ds_key:
                    studio["dataSources"] = {"primary": ds_key}
                    flabel = text(inp, "fieldForLabel")
                    fvalue = text(inp, "fieldForValue") or flabel
                    flabel = flabel or fvalue
                    if fvalue:
                        studio["encoding"] = {"label": f"primary.{flabel}", "value": f"primary.{fvalue}"}
                    else:
                        self.r.add("manual", loc, "dynamic input without fieldForLabel/fieldForValue",
                                   "add an encoding block naming the label and value fields")
                    if any(t in tokens_in(text(search, "query") or "") for t in self.input_tokens()):
                        studio["options"]["isCascadingInput"] = True
                        self.r.add("converted", loc, "cascading input (its search uses another input's token)")
            for attr in ("prefix", "suffix", "valuePrefix", "valueSuffix", "delimiter"):
                v = inp.findtext(attr)
                if v is None:
                    continue
                if itype in ("text", "dropdown") and attr in ("prefix", "suffix"):
                    studio["options"][attr] = v
                    self.r.add("approximated", loc, f"{attr} kept on the input",
                               "verify the token value after a page reload; if it is wrapped twice, move the "
                               "prefix/suffix into the SPL")
                else:
                    self.r.add("manual", loc, f"<{attr}>{v}</{attr}> not converted",
                               "Studio does not apply valuePrefix/valueSuffix/delimiter to multiselect tokens: "
                               "rewrite the SPL around the plain comma-separated value, e.g. field IN ($tok$), "
                               "after checking the token's real value in the editor (quote values with spaces)")
            if inp.get("searchWhenChanged"):
                self.r.add("info", loc, "searchWhenChanged dropped (Studio applies changes immediately "
                           "unless the submit button is enabled)")
            change = inp.find("change")
            if change is not None:
                self.r.add("manual", loc, "<change> handler not converted",
                           "see tokens-and-interactivity.md (change handlers)")
        if inp.get("depends") or inp.get("rejects"):
            self.r.add("manual", loc, "depends/rejects on an input not converted")
        self.inputs[key] = studio
        self.input_order.append(key)
        self.r.add("converted", loc, f"{itype} input -> {studio['type']}")

    def input_tokens(self):
        return {i["options"].get("token") for i in self.inputs.values()}

    # -- rows, panels, layout --------------------------------------------

    current_y = 0

    def convert_rows(self, root):
        self.current_y = 0
        for ri, row in enumerate(root.findall("row"), 1):
            panels = row.findall("panel")
            if not panels:
                # Old syntax: visualizations directly in the row, each one a panel.
                panels = [c for c in row if c.tag in VIZ_TAGS]
                columns = [[(p, None)] for p in panels]
            else:
                columns = []
                for p in panels:
                    items = [(c, p) for c in p if c.tag in VIZ_TAGS]
                    for inp in p.findall("input"):
                        self.convert_input(inp, f"row {ri} panel input")
                        self.r.add("approximated", f"row {ri}", "panel-level input moved to the global inputs")
                    columns.append(items)
            columns = [c for c in columns if c]
            if not columns:
                continue
            row_cond = self.visibility(row, f"row {ri}")
            self.layout_row(ri, columns, row_cond)

    def layout_row(self, ri, columns, row_cond):
        built = []
        for ci, items in enumerate(columns):
            col = []
            for el, panel in items:
                where = f"row {ri} panel {ci + 1} <{el.tag}>"
                key, height = self.convert_viz(el, panel, where)
                if key is None:
                    continue
                cond = list(row_cond)
                if panel is not None:
                    cond += self.visibility(panel, where)
                cond += self.visibility(el, where)
                if cond:
                    vis = self.visualizations[key].setdefault("containerOptions", {}).setdefault("visibility", {})
                    for show, cid in cond:
                        lst = vis.setdefault("showConditions" if show else "hideConditions", [])
                        if cid not in lst:
                            lst.append(cid)
                col.append([key, height])
            built.append(col)
        dropped = sum(1 for col in built if not col)
        built = [col for col in built if col]
        if not built:
            return
        if dropped:
            self.r.add("info", f"row {ri}", f"{dropped} panel(s) without a convertible visualization removed; "
                       "the remaining panels share the row width")
        n = len(built)
        widths = [self.width // n] * n
        widths[-1] += self.width - sum(widths)
        if self.layout_type == "grid":
            # Every column must end at the same y, or the grid leaves a hole.
            row_h = max((sum(h for _, h in col) for col in built if col), default=0)
            for col in built:
                if col:
                    col[-1][1] += row_h - sum(h for _, h in col)
        x = 0
        row_h = 0
        for ci, col in enumerate(built):
            y = self.current_y
            for key, h in col:
                self.structure.append({"item": key, "type": "block",
                                       "position": {"x": x, "y": y, "w": widths[ci], "h": h}})
                y += h
            row_h = max(row_h, y - self.current_y)
            x += widths[ci]
        self.current_y += row_h

    def visibility(self, el, where):
        """depends/rejects -> list of (is_show, condition_key)."""
        out = []
        for attr, show in (("depends", True), ("rejects", False)):
            raw = el.get(attr)
            if not raw:
                continue
            toks = sorted(tokens_in(raw))
            if not toks:
                continue
            key = ("show_" if show else "hide_") + ("_and_" if show else "_or_").join(
                re.sub(r"\W", "_", t) for t in toks)
            if show:
                value = " and ".join(f"isSet(${t}$)" for t in toks)
            else:
                value = " or ".join(f"isSet(${t}$)" for t in toks)
            self.conditions[key] = {"name": key, "value": value}
            self.r.add("approximated", where, f"{attr}=\"{raw}\" -> condition {key}",
                       "visibility conditions need a Studio version with show/hide conditions; "
                       "check the panel appears and disappears as the token changes")
            out.append((show, key))
        return out

    # -- visualizations ---------------------------------------------------

    def convert_viz(self, el, panel, where):
        opts = options_of(el)
        title = text(el, "title") or (text(panel, "title") if panel is not None else None)
        desc = text(el, "description")
        key = safe_id(el.get("id") or title or el.tag, "viz", self.ids)
        viz = {}
        if title:
            viz["title"] = title
        if desc:
            viz["description"] = desc
        height = px(opts.get("height")) or DEFAULT_HEIGHT.get(el.tag, 300)

        if el.tag == "html":
            md, dropped = html_to_markdown(el)
            if not md:
                self.r.add("manual", where, "html panel has no visible content (scripts, styles or an empty "
                           "container filled by custom JavaScript); skipped")
                return None, 0
            if title and not md.startswith("#"):
                md = f"## {title}\n\n{md}"
                viz.pop("title", None)
            viz["type"] = "splunk.markdown"
            viz["options"] = {"markdown": md}
            if dropped:
                self.r.add("approximated", where, "html converted to markdown; dropped: "
                           + ", ".join(sorted(dropped)))
            else:
                self.r.add("converted", where, "html -> markdown")
            self.visualizations[key] = viz
            return key, height

        search = el.find("search")
        ds_key = None
        if search is not None:
            ds_key = self.convert_search(search, label=title or el.tag, where=where)
        elif panel is not None and panel.find("search") is not None:
            ds_key = self.convert_search(panel.find("search"), label=title or el.tag, where=where)
        elif any(el.find(t) is not None for t in ("searchString", "searchName", "searchTemplate")):
            # Simple XML 1.0: the search is written directly in the visualization element.
            ds_key = self.convert_search(el, label=title or el.tag, where=where, legacy=True)
            self.r.add("info", where, "Simple XML 1.0 search syntax (searchString/searchName) converted")
        elif el.find("searchPostProcess") is not None and self.root.find("searchTemplate") is not None:
            ds_key = self.legacy_postprocess(el, title, where)
        if ds_key:
            viz["dataSources"] = {"primary": ds_key}
        elif el.tag != "html":
            self.r.add("manual", where, "visualization without a search")

        o = {}
        if el.tag == "chart":
            ctype = opts.get("charting.chart", "column")
            if ctype in CHART_TYPES:
                viz["type"] = CHART_TYPES[ctype]
            elif ctype == "radialGauge":
                viz["type"] = "splunk.singlevalueradial"
                self.r.add("approximated", where, "radialGauge -> splunk.singlevalueradial (no radial gauge in Studio)")
            else:
                viz["type"] = "splunk.column"
                self.r.add("approximated", where, f"chart type '{ctype}' -> splunk.column")
            self.chart_options(opts, o, viz["type"], where)
        elif el.tag == "single":
            viz["type"] = "splunk.singlevalue"
            self.pending_context = None
            self.single_options(opts, o, where, search)
            if self.pending_context:
                viz["context"] = self.pending_context
        elif el.tag == "table":
            viz["type"] = "splunk.table"
            if opts.get("count", "").isdigit():
                o["count"] = int(opts["count"])
            if opts.get("rowNumbers") in ("true", "1"):
                o["showRowNumbers"] = True
            if opts.get("overlay") in ("heatmap", "highlow"):
                o["dataOverlayMode"] = opts["overlay"]
            if el.findall("format"):
                self.r.add("manual", where, "<format> (cell colouring/number formatting) not converted",
                           "use the table's columnFormat options; see layout-and-visuals.md")
        elif el.tag == "event":
            viz["type"] = "splunk.events"
        elif el.tag == "map":
            viz["type"] = "splunk.map"
            mtype = opts.get("mapping.type", "marker")
            o["layers"] = [{"type": "choropleth" if mtype == "choropleth" else "bubble"}]
            self.r.add("approximated", where, f"map ({mtype}) -> splunk.map; check centre, zoom and layer fields")
        elif el.tag == "viz":
            viz["type"] = "splunk.table"
            self.r.add("manual", where, f"custom visualization '{el.get('type')}' replaced by a table",
                       "legacy custom visualizations do not run in Studio; rebuild it as a Studio "
                       "custom visualization (framework_type = studio_visualization)")
        if o:
            viz["options"] = o
        if opts.get("refresh.display") == "none" or opts.get("refresh.link.visible") == "false":
            viz["showLastUpdated"] = False

        handlers = self.convert_drilldown(el, opts, where)
        if handlers:
            viz["eventHandlers"] = handlers
        self.visualizations[key] = viz
        self.r.add("converted", where, f"<{el.tag}> -> {viz['type']}")
        return key, height

    def chart_options(self, opts, o, vtype, where):
        simple = {
            "charting.axisTitleX.text": "xAxisTitleText",
            "charting.axisTitleY.text": "yAxisTitleText",
        }
        for src, dst in simple.items():
            if opts.get(src):
                o[dst] = opts[src]
        if opts.get("charting.axisTitleX.visibility") == "collapsed":
            o["xAxisTitleVisibility"] = "hide"
        if opts.get("charting.axisTitleY.visibility") == "collapsed":
            o["yAxisTitleVisibility"] = "hide"
        lp = opts.get("charting.legend.placement")
        if lp:
            o["legendDisplay"] = "off" if lp == "none" else lp
        sm = opts.get("charting.chart.stackMode")
        if sm in ("stacked", "stacked100"):
            o["stackMode"] = sm
        dl = opts.get("charting.chart.showDataLabels")
        if dl in ("all", "minmax"):
            o["dataValuesDisplay"] = dl
        nv = opts.get("charting.chart.nullValueMode")
        if nv in ("gaps", "zero", "connect"):
            o["nullValueDisplay"] = nv
        if opts.get("charting.axisY.scale") == "log":
            o["yAxisScale"] = "log"
        ov = opts.get("charting.chart.overlayFields")
        if ov:
            o["overlayFields"] = [f.strip() for f in ov.split(",") if f.strip()]
        fc = opts.get("charting.fieldColors")
        if fc:
            colors = dict(re.findall(r'"?([^":,{}]+)"?\s*:\s*(0x[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{6})', fc))
            if colors:
                o["seriesColorsByField"] = {k.strip(): "#" + v[2:] if v.startswith("0x") else v
                                            for k, v in colors.items()}
                self.r.add("approximated", where, "fieldColors -> seriesColorsByField; check colours render")
        sc = opts.get("charting.seriesColors")
        if sc:
            cols = re.findall(r"0x[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{6}", sc)
            if cols:
                o["seriesColors"] = ["#" + c[2:] if c.startswith("0x") else c for c in cols]
        handled = {"charting.chart", "charting.axisTitleX.text", "charting.axisTitleY.text",
                   "charting.legend.placement", "charting.chart.stackMode", "charting.chart.showDataLabels",
                   "charting.chart.nullValueMode", "charting.axisY.scale", "charting.chart.overlayFields",
                   "charting.fieldColors", "charting.seriesColors", "charting.axisTitleX.visibility",
                   "charting.axisTitleY.visibility", "height", "refresh.display", "drilldown",
                   "charting.drilldown", "refresh.link.visible", "refresh.time.visible"}
        rest = sorted(k for k in opts if k.startswith("charting.") and k not in handled)
        if rest:
            self.r.add("approximated", where, "chart options not converted: " + ", ".join(rest[:12])
                       + (" ..." if len(rest) > 12 else ""))

    def single_options(self, opts, o, where, search):
        if opts.get("underLabel"):
            o["underLabel"] = opts["underLabel"]
        if opts.get("unit"):
            o["unit"] = opts["unit"]
            o["unitPosition"] = "before" if opts.get("unitPosition") == "before" else "after"
        prec = opts.get("numberPrecision")
        if prec and re.fullmatch(r"0(\.0+)?", prec):
            o["numberPrecision"] = len(prec.split(".")[1]) if "." in prec else 0
        if opts.get("useThousandSeparators") in ("false", "0"):
            o["shouldUseThousandSeparators"] = False
        if opts.get("field"):
            o["sparklineValues"] = f"> primary | seriesByName('{opts['field']}')"
            o["majorValue"] = "> sparklineValues | lastPoint()"
            o["trendValue"] = "> sparklineValues | delta(-2)"
            self.r.add("converted", where, f"single value on field {opts['field']} with sparkline and trend")
        if opts.get("showSparkline") in ("false", "0", "off", "no"):
            o["sparklineDisplay"] = "off"
        if opts.get("showTrendIndicator") in ("false", "0", "off", "no"):
            o["trendDisplay"] = "off"
        colors = re.findall(r"0x[0-9A-Fa-f]{6}|#[0-9A-Fa-f]{6}", opts.get("rangeColors", ""))
        values = re.findall(r"-?\d+(?:\.\d+)?", opts.get("rangeValues", ""))
        if opts.get("useColors") in ("true", "1") and colors and len(colors) == len(values) + 1:
            colors = ["#" + c[2:] if c.startswith("0x") else c for c in colors]
            ranges = []
            for i, c in enumerate(colors):
                r = {"value": c}
                if i > 0:
                    r["from"] = float(values[i - 1])
                if i < len(values):
                    r["to"] = float(values[i])
                ranges.append(r)
            ranges.reverse()
            target = "backgroundColor" if opts.get("colorMode") == "block" else "majorColor"
            o[target] = "> majorValue | rangeValue(convertedColorRange)"
            self.pending_context = {"convertedColorRange": ranges}
            self.r.add("converted", where, f"range colours -> {target} (rangeValue)")
        elif opts.get("useColors") in ("true", "1"):
            self.r.add("manual", where, "single value colouring not converted (trend colouring or "
                       "rangeColors/rangeValues mismatch)", "see layout-and-visuals.md (single value)")
        query = text(search, "query") if search is not None else ""
        if not opts.get("field") and re.search(r"\|\s*timechart\b", query or ""):
            self.r.add("approximated", where, "timechart single value without 'field': no sparkline",
                       "set sparklineValues to > primary | seriesByName('<field>') to restore it")

    # -- drilldown --------------------------------------------------------
    # Mirrors Splunk's own converter (Dashboard Studio 1.26, "Clone in Dashboard Studio"):
    # <set> and <link> convert; <unset>, <eval> and <condition> do not.

    DEFAULT_DRILLDOWN_TYPES = {"table", "chart", "map"}

    def click_key(self, token, el_tag):
        """Classic click token -> Studio payload key, or None when there is no equivalent."""
        if token == "$click.name2$" or (token == "$click.name$" and el_tag in ("event", "map", "single")):
            return "name"
        if token == "$click.value2$" or (token == "$click.value$" and el_tag in ("event", "map", "single")):
            return "value"
        m = re.fullmatch(r"\$row\.([^$|]+)\$", token)
        if m:
            return f"row.{m.group(1)}.value"
        return None

    def convert_drilldown(self, el, opts, where):
        dd = el.find("drilldown")
        mode = opts.get("drilldown") or opts.get("charting.drilldown") or opts.get("list.drilldown") \
            or opts.get("table.drilldown") or opts.get("mapping.drilldown")
        sets, links = [], []
        if dd is not None:
            for child in dd:
                if child.tag == "set" and child.get("token"):
                    val = (child.text or "").strip()
                    bare = re.sub(r"\|[a-z]+\$$", "$", val)
                    if "$" not in val:
                        sets.append({"token": child.get("token"), "value": val})
                    elif self.click_key(bare, el.tag):
                        sets.append({"token": child.get("token"), "key": self.click_key(bare, el.tag)})
                    else:
                        self.r.add("manual", where, f"<set token=\"{child.get('token')}\">{val}</set> not converted",
                                   "on tables and charts $click.value$ is the first column of the row: "
                                   "use $row.<field>$ in the classic XML, or key row.<field>.value in Studio")
                elif child.tag == "link":
                    links.append(child)
                else:
                    self.r.add("manual", where, f"<drilldown><{child.tag}> not converted",
                               "see tokens-and-interactivity.md (drilldown)")
        out = []
        if sets:
            out.append({"type": "drilldown.setToken", "options": {"tokens": sets}})
            self.r.add("converted", where, f"drilldown sets {len(sets)} token(s)")
        elif links:
            if len(links) > 1:
                self.r.add("manual", where, "several <link> elements: only the first was converted")
            out.append(self.link_handler(links[0], el.tag, where))
        if out:
            return out
        if mode == "none":
            return []
        if mode or el.tag in self.DEFAULT_DRILLDOWN_TYPES:
            self.r.add("info", where, "classic default drilldown (open in search) -> drilldown.linkToSearch")
            return [{"type": "drilldown.linkToSearch", "options": {"type": "auto", "newTab": False}}]
        return []

    def link_handler(self, link, el_tag, where):
        url = html.unescape((link.text or "").strip())
        new_tab = link.get("target", "_blank") != "_self"
        for tok, filt in re.findall(r"\$((?:click|row)\.[^$|]+)((?:\|[a-z]+)*)\$", url):
            key = self.click_key(f"${tok}$", el_tag)
            if key:
                url = url.replace(f"${tok}{filt}$", f"${key}{filt}$")
            else:
                self.r.add("manual", where, f"link token ${tok}$ has no Studio equivalent here")
        m = re.match(r"^(?:/app/[^/]+/)?search\?(.*)$", url)
        if m:
            q = urllib.parse.parse_qs(m.group(1), keep_blank_values=True)
            opts = {"type": "custom", "query": (q.get("q") or [""])[0], "newTab": new_tab}
            if q.get("earliest"):
                opts["earliest"] = q["earliest"][0]
            if q.get("latest"):
                opts["latest"] = q["latest"][0]
            self.r.add("converted", where, "link -> drilldown.linkToSearch")
            return {"type": "drilldown.linkToSearch", "options": opts}
        m = re.match(r"^/?(?:app/([^/]+)/)?report\?s=(.*)$", url.lstrip("/") if url.startswith("/app/") else url)
        if m:
            self.r.add("converted", where, "link -> drilldown.linkToReport")
            return {"type": "drilldown.linkToReport",
                    "options": {"app": m.group(1) or "", "report": urllib.parse.unquote(m.group(2)),
                                "newTab": new_tab}}
        if re.match(r"^https?://", url):
            self.r.add("approximated", where, "link -> drilldown.customUrl",
                       "external domains may trigger a redirect warning unless listed as trusted "
                       "(web-features.conf, dashboards_trusted_domain.*)")
            return {"type": "drilldown.customUrl", "options": {"url": url, "newTab": new_tab}}
        path, _, query = url.partition("?")
        parts = path.strip("/").split("/")
        if len(parts) == 3 and parts[0] == "app":
            tokens = []
            for k, v in urllib.parse.parse_qsl(query, keep_blank_values=True):
                if not re.search(r"\|[snuh]\$", v):
                    v = v.strip("$")
                tokens.append({"token": k, "value": v})
            self.r.add("converted", where, f"link -> drilldown.linkToDashboard ({parts[1]}/{parts[2]})",
                       "the target dashboard must accept the same token names (form.<token>)")
            return {"type": "drilldown.linkToDashboard",
                    "options": {"app": parts[1], "dashboard": parts[2], "tokens": tokens, "newTab": new_tab}}
        self.r.add("approximated", where, "relative link -> drilldown.customUrl")
        return {"type": "drilldown.customUrl", "options": {"url": url, "newTab": new_tab}}

    # -- token rewrites ---------------------------------------------------

    def apply_token_rewrites(self):
        if not self.token_rewrites:
            return
        set_elsewhere = set(self.default_tokens) | self.input_tokens()
        for vz in self.visualizations.values():
            for h in vz.get("eventHandlers", []):
                for t in h.get("options", {}).get("tokens", []):
                    set_elsewhere.add(t.get("token"))
        rewrites = {k: v for k, v in self.token_rewrites.items() if k not in set_elsewhere}
        for k in set(self.token_rewrites) - set(rewrites):
            self.r.add("manual", "tokens", f"token {k} is set by a search handler and elsewhere; not rewritten")

        def sub(s):
            for tok, target in rewrites.items():
                s = re.sub(r"\$" + re.escape(tok) + r"((?:\|[a-z]+)?)\$", "$" + target + r"\1$", s)
            return s

        def walk(obj):
            if isinstance(obj, dict):
                return {k: walk(v) for k, v in obj.items()}
            if isinstance(obj, list):
                return [walk(v) for v in obj]
            if isinstance(obj, str):
                return sub(obj)
            return obj

        self.data_sources = walk(self.data_sources)
        self.visualizations = walk(self.visualizations)
        self.conditions = walk(self.conditions)


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

def wrapper(definition, theme):
    body = json.dumps(definition, indent=4, ensure_ascii=False)
    body = body.replace("]]>", "]]]]><![CDATA[>")
    label = html.escape(definition.get("title", ""))
    desc = html.escape(definition.get("description", ""))
    return (f'<dashboard version="2" theme="{theme}">\n'
            f"    <label>{label}</label>\n"
            f"    <description>{desc}</description>\n"
            f"    <definition><![CDATA[\n{body}\n    ]]></definition>\n"
            f'    <meta type="hiddenElements"><![CDATA[\n{{"hideEdit": false, "hideOpenInSearch": false, '
            f'"hideExport": false}}\n    ]]></meta>\n'
            f"</dashboard>\n")


def main():
    ap = argparse.ArgumentParser(description="Convert classic Simple XML to Dashboard Studio JSON.")
    ap.add_argument("source", help="Simple XML file, or - for stdin")
    ap.add_argument("--layout", choices=("grid", "absolute"), default="grid")
    ap.add_argument("--width", type=int, default=1200)
    ap.add_argument("--theme", choices=("light", "dark"))
    ap.add_argument("--wrapper", action="store_true", help="print the <dashboard version=\"2\"> XML")
    ap.add_argument("--out", help="write the Studio XML wrapper to this file")
    ap.add_argument("--report", help="write the conversion report to this JSON file")
    args = ap.parse_args()

    raw = sys.stdin.read() if args.source == "-" else open(args.source, encoding="utf-8").read()
    try:
        root = ET.fromstring(raw.encode("utf-8"))
    except ET.ParseError as e:
        print(json.dumps({"error": f"not well-formed XML: {e}"}), file=sys.stderr)
        sys.exit(2)
    conv = Converter(root, layout=args.layout, width=args.width, theme=args.theme)
    try:
        definition, theme = conv.run()
    except NotConvertible as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(2)
    report = {"summary": conv.r.summary(), **conv.r.items}
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(wrapper(definition, theme))
    if args.report:
        with open(args.report, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=1, ensure_ascii=False)
    if args.wrapper:
        sys.stdout.write(wrapper(definition, theme))
    elif not args.out:
        json.dump({"definition": definition, "report": report}, sys.stdout, indent=1, ensure_ascii=False)
        sys.stdout.write("\n")
    else:
        json.dump({"written": args.out, "summary": report["summary"]}, sys.stdout)
        sys.stdout.write("\n")


if __name__ == "__main__":
    main()
