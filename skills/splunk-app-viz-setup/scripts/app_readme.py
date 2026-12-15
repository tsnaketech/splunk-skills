#!/usr/bin/env python3
"""
Generate an app's README in several languages from what the app actually contains.

Standard library only. Reads default/app.conf, the setup page field spec (if any)
and the visualizations (from a @splunk/create project, or already in the app), and
writes README.md (English) plus README.<lang>.md at the app's root, each with a
language selector. Fixed text comes from readme_i18n/<lang>.json; the app's own
text (title, description, field labels and help, viz names) is used as written,
unless the spec gives a translation:

    "readme": {
      "description": {"en": "...", "fr": "...", "ja": "..."},
      "support": "https://example.com/support",       # or {"en": "...", "fr": "..."}
      "tested_versions": "...",
      "visualizations": {"gauge": {"names": {"fr": "Jauge"}, "descriptions": {"fr": "..."}}},
    },
    "fields": [{"name": "api_url", "label": "API URL",
                "labels": {"fr": "URL de l'API"}, "help": "...", "helps": {"fr": "..."}}]

Usage:
    python3 app_readme.py --app-dir ./my_app [--spec fields.json] [--project ./viz-project]
                          [--langs en,fr,de,es,it,ja,ko,zh-CN,zh-TW] [--force] [--dry-run]

Not the app's README/ folder: that one holds .conf.spec files and is left alone.
Existing README files are not overwritten without --force.
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CATALOG_DIR = os.path.join(HERE, "readme_i18n")
LANGS = ["en", "fr", "de", "es", "it", "ja", "ko", "zh-CN", "zh-TW"]
NATIVE = {"en": "English", "fr": "Français", "de": "Deutsch", "es": "Español", "it": "Italiano",
          "ja": "日本語", "ko": "한국어", "zh-CN": "简体中文", "zh-TW": "繁體中文"}
LIST_SEP = {"ja": "、", "zh-CN": "、", "zh-TW": "、"}
SENTENCE_SEP = {"ja": "。", "zh-CN": "。", "zh-TW": "。"}


def fail(msg):
    sys.stderr.write(f"error: {msg}\n")
    sys.exit(2)


def parse_conf(path):
    out, cur, pending = {}, None, ""
    if not os.path.isfile(path):
        return out
    for raw in open(path, encoding="utf-8", errors="replace"):
        line = pending + raw.rstrip("\r\n")
        if line.endswith("\\"):
            pending = line[:-1] + "\n"
            continue
        pending = ""
        m = re.match(r"^\s*\[(.*)\]\s*$", line)
        if m:
            cur = m.group(1)
            out.setdefault(cur, {})
        elif cur is not None and "=" in line and not line.lstrip().startswith(("#", ";")):
            k, _, v = line.partition("=")
            out[cur][k.strip()] = v.strip()
    return out


def load_catalogs(langs):
    base = json.load(open(os.path.join(CATALOG_DIR, "en.json"), encoding="utf-8"))
    cats, problems = {}, []
    for lang in langs:
        path = os.path.join(CATALOG_DIR, f"{lang}.json")
        if not os.path.isfile(path):
            fail(f"no catalog for {lang}: {path}")
        cat = json.load(open(path, encoding="utf-8"))
        for k, v in base.items():
            if k.startswith("_"):
                continue
            if k not in cat:
                problems.append(f"{lang}: missing {k} (English used)")
                cat[k] = v
                continue
            if sorted(re.findall(r"\{\w+\}", v)) != sorted(re.findall(r"\{\w+\}", cat[k])):
                problems.append(f"{lang}: {k} placeholders differ from English (English used)")
                cat[k] = v
            elif v.count("`") != cat[k].count("`"):
                problems.append(f"{lang}: {k} code spans differ from English (English used)")
                cat[k] = v
        cats[lang] = cat
    return cats, problems


def collect_vizs(app_dir, project):
    vizs = []
    if project:
        vdir = os.path.join(project, "visualizations")
        for name in sorted(os.listdir(vdir)) if os.path.isdir(vdir) else []:
            cfg = os.path.join(vdir, name, "config.json")
            if os.path.isfile(cfg):
                vizs.append((name, json.load(open(cfg, encoding="utf-8"))))
    else:
        vconf = parse_conf(os.path.join(app_dir, "default", "visualizations.conf"))
        sdir = os.path.join(app_dir, "appserver", "static", "visualizations")
        for name, kv in sorted(vconf.items()):
            if kv.get("framework_type") != "studio_visualization":
                continue
            cfg = os.path.join(sdir, name, "config.json")
            config = json.load(open(cfg, encoding="utf-8")) if os.path.isfile(cfg) else {}
            config.setdefault("config", {}).setdefault("name", kv.get("label", name))
            config["config"].setdefault("description", kv.get("description", ""))
            vizs.append((name, config))
    return vizs


def md_cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def pick(translations, lang, default):
    if isinstance(translations, dict):
        return translations.get(lang) or translations.get("en") or default
    return default


def render(lang, t, ctx, langs):
    out = [f"# {ctx['title']}", ""]
    others = [f"[{NATIVE[l]}](./{readme_name(l)})" for l in langs if l != lang]
    if others:
        out += ["*" + " · ".join(others) + "*", ""]
    desc = pick(ctx["readme"].get("description"), lang, ctx["description"])
    if desc:
        out += [desc, ""]

    out += [f"## {t['contents_title']}", ""]
    if ctx["vizs"]:
        out.append("- " + t["contents_viz"].format(count=len(ctx["vizs"])))
    if ctx["spec"]:
        out.append("- " + t["contents_setup"])
    out.append("")

    out += [f"## {t['requirements_title']}", "", "- " + t["requirements_platform"]]
    if ctx["vizs"]:
        out.append("- " + t["requirements_studio"])
    if ctx["readme"].get("tested_versions"):
        out.append("- " + t["requirements_tested"].format(versions=ctx["readme"]["tested_versions"]))
    out.append("")

    out += [f"## {t['install_title']}", "",
            "1. " + t["install_web"].format(archive=ctx["archive"]),
            "2. " + t["install_restart"], "",
            "- " + t["install_shc"], "- " + t["install_cloud"], ""]

    spec = ctx["spec"]
    if spec:
        sep = LIST_SEP.get(lang, ", ")
        out += [f"## {t['setup_title']}", "", t["setup_intro"], "",
                f"| {t['setup_col_setting']} | {t['setup_col_type']} | {t['setup_col_required']} | "
                f"{t['setup_col_description']} |", "|---|---|---|---|"]
        for f in spec["fields"]:
            notes = [pick(f.get("helps"), lang, f.get("help", ""))]
            if f["type"] == "int" and ("min" in f or "max" in f):
                notes.append(t["setup_range"].format(min=f.get("min", "−∞"), max=f.get("max", "+∞")))
            if f["type"] == "select":
                notes.append(t["setup_choices"].format(choices=sep.join(f"`{c}`" for c in f["choices"])))
            if "default" in f and f["type"] != "secret":
                d = f["default"]
                if f["type"] == "bool":
                    d = t["setup_yes"] if d in (True, 1, "1", "true") else t["setup_no"]
                notes.append(t["setup_default"].format(value=d))
            label = pick(f.get("labels"), lang, f.get("label", f["name"]))
            out.append(f"| {md_cell(label)} | {t['type_' + f['type']]} | "
                       f"{t['setup_yes'] if f.get('required') else t['setup_no']} | "
                       f"{md_cell(SENTENCE_SEP.get(lang, '. ').join(n.rstrip('.。') for n in notes if n))} |")
        out += ["", t["setup_storage"].format(conf_file=spec["conf_file"], stanza=spec["stanza"])]
        secrets = [f["name"] for f in spec["fields"] if f["type"] == "secret"]
        if secrets:
            out += ["", t["setup_secrets"].format(names=sep.join(f"`{s}`" for s in secrets),
                                                   realm=spec["realm"])]
        out.append("")

    if ctx["vizs"]:
        out += [f"## {t['viz_title']}", "",
                f"| {t['viz_col_name']} | {t['viz_col_type']} | {t['viz_col_description']} |", "|---|---|---|"]
        for name, cfg in ctx["vizs"]:
            inner = cfg.get("config", {})
            tr = ctx["readme"].get("visualizations", {}).get(name, {})
            out.append(f"| {md_cell(pick(tr.get('names'), lang, inner.get('name') or name))} | "
                       f"`{ctx['app_id']}.{name}` | "
                       f"{md_cell(pick(tr.get('descriptions'), lang, inner.get('description', '')))} |")
        out += ["", t["viz_howto"], ""]

    out += [f"## {t['upgrade_title']}", "", t["upgrade_body"], "",
            f"## {t['uninstall_title']}", "", t["uninstall_body"], ""]
    if ctx["support"]:
        support = pick(ctx["support"], lang, "") if isinstance(ctx["support"], dict) else ctx["support"]
        out += [f"## {t['support_title']}", "", t["support_body"].format(support=support), ""]
    return "\n".join(out)


def readme_name(lang):
    return "README.md" if lang == "en" else f"README.{lang}.md"


def main():
    ap = argparse.ArgumentParser(description="Generate multilingual READMEs for a Splunk app.")
    ap.add_argument("--app-dir", required=True)
    ap.add_argument("--spec", help="setup page field spec used with setup_page.py")
    ap.add_argument("--project", help="@splunk/create dashboard-studio-extension project")
    ap.add_argument("--langs", default=",".join(LANGS))
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    langs = [l.strip() for l in a.langs.split(",") if l.strip()]
    unknown = [l for l in langs if l not in NATIVE]
    if unknown:
        fail(f"unknown language(s) {unknown}; available: {', '.join(LANGS)}")
    if "en" not in langs:
        langs.insert(0, "en")

    app = parse_conf(os.path.join(a.app_dir, "default", "app.conf"))
    app_id = app.get("package", {}).get("id") or app.get("id", {}).get("name")
    if not app_id:
        fail("default/app.conf has no [package] id")
    version = app.get("id", {}).get("version") or app.get("launcher", {}).get("version") or "x.y.z"

    spec = None
    readme = {}
    if a.spec:
        spec = json.load(open(a.spec, encoding="utf-8"))
        spec.setdefault("conf_file", f"{spec.get('app_id', app_id).lower().replace('.', '_')}_settings")
        spec.setdefault("stanza", "general")
        spec.setdefault("realm", spec.get("app_id", app_id))
        for f in spec.get("fields", []):
            f.setdefault("type", "text")
            f.setdefault("label", f["name"].replace("_", " ").capitalize())
        readme = spec.get("readme", {})
    ctx = {
        "app_id": app_id,
        "title": app.get("ui", {}).get("label") or app_id,
        "description": app.get("launcher", {}).get("description", ""),
        "archive": f"{app_id}-{version}.tar.gz",
        "spec": spec,
        "readme": readme,
        "vizs": collect_vizs(a.app_dir, a.project),
        "support": readme.get("support") or "",
    }

    cats, problems = load_catalogs(langs)
    notes = []
    for lang in langs:
        path = os.path.join(a.app_dir, readme_name(lang))
        if os.path.exists(path) and not a.force:
            notes.append(f"exists, not overwritten (use --force): {path}")
            continue
        text = render(lang, cats[lang], ctx, langs)
        if not a.dry_run:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        notes.append(f"{'would write' if a.dry_run else 'wrote'} {path}")
    untranslated = [f["name"] for f in (spec or {}).get("fields", []) if not f.get("labels")]
    json.dump({"languages": langs, "changes": notes, "catalog_problems": problems,
               "not_translated": {"description": not readme.get("description"),
                                  "field_labels": untranslated,
                                  "visualizations": [n for n, _ in ctx["vizs"]
                                                     if n not in readme.get("visualizations", {})]}},
              sys.stdout, indent=1, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
