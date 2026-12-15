#!/usr/bin/env python3
"""
Package one Splunk app from a Studio visualization project plus any other app files.

Standard library only. Use it instead of `yarn package` when the app holds more than
visualizations (a setup page, views, nav, conf files, lookups): the official packager
stages only app.conf and the built visualizations, regenerates default.meta and
visualizations.conf, and silently leaves every other file out.

Usage:
    python3 package_app.py --app-dir ./my_app --project ./my-viz-project --out ./dist
    python3 package_app.py --app-dir ./my_app --out ./dist          # no visualizations

--app-dir   a normal Splunk app tree (default/, metadata/, appserver/, README/, ...).
            Its default/app.conf is the identity, unless --project has
            package/app/app.conf and --app-dir has none.
--project   a @splunk/create dashboard-studio-extension project, already built
            (`yarn build:prod`): visualizations/<viz>/config.json + dist/<viz>/visualization.js

What it does:
    * copies --app-dir, skipping local/, *.pyc, __pycache__, .git, node_modules, .DS_Store
    * adds each built viz as appserver/static/visualizations/<viz>/{visualization.js,config.json}
    * merges default/visualizations.conf: one stanza per viz with
      framework_type = studio_visualization (existing stanzas kept)
    * merges metadata/default.meta: [visualizations/<viz>] export = system, so dashboards
      in other apps can use the viz
    * replaces the build placeholder in app.conf, writes app.manifest if missing
    * writes <out>/<id>-<version>.tar.gz (installable as a .spl / .tgz)
"""

import argparse
import io
import json
import os
import re
import shutil
import sys
import tarfile
import time

SKIP_DIRS = {"local", ".git", "node_modules", "__pycache__", ".svn"}
SKIP_FILES = {".DS_Store", "local.meta", "Thumbs.db"}
VIZ_NAME = re.compile(r"^[a-z0-9_]+$")


def fail(msg):
    sys.stderr.write(f"error: {msg}\n")
    sys.exit(2)


def parse_conf(text):
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^\s*\[(.*)\]\s*$", line)
        if m:
            cur = m.group(1)
            out.setdefault(cur, {})
        elif cur is not None and "=" in line and not line.lstrip().startswith("#"):
            k, _, v = line.partition("=")
            out[cur][k.strip()] = v.strip()
    return out


def append_stanzas(path, stanzas):
    """Append stanzas (dict name -> dict) whose names are not already in the file."""
    text = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
    have = parse_conf(text)
    added = []
    for name, kv in stanzas.items():
        if name in have:
            missing = {k: v for k, v in kv.items() if k not in have[name]}
            if missing:
                pat = re.compile(r"(^\s*\[" + re.escape(name) + r"\]\s*\n)", re.M)
                text = pat.sub(lambda m: m.group(1) + "".join(f"{k} = {v}\n" for k, v in missing.items()),
                               text, count=1)
                added.append(f"[{name}] +{','.join(missing)}")
            continue
        block = f"[{name}]\n" + "".join(f"{k} = {v}\n" for k, v in kv.items())
        text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + block
        added.append(f"[{name}]")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text if text.endswith("\n") else text + "\n")
    return added


def copy_tree(src, dst):
    for root, dirs, files in os.walk(src):
        rel = os.path.relpath(root, src)
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not (rel == "." and d in ("dist", "stage"))]
        for f in files:
            if f in SKIP_FILES or f.endswith((".pyc", ".pyo")):
                continue
            target = os.path.join(dst, rel, f)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            shutil.copy2(os.path.join(root, f), target)


def collect_vizs(project):
    vdir = os.path.join(project, "visualizations")
    if not os.path.isdir(vdir):
        fail(f"{project} has no visualizations/ directory")
    out = []
    for name in sorted(os.listdir(vdir)):
        cfg = os.path.join(vdir, name, "config.json")
        if not os.path.isfile(cfg):
            continue
        if not VIZ_NAME.match(name):
            fail(f"visualization directory {name!r}: use lowercase letters, digits, underscores")
        js = os.path.join(project, "dist", name, "visualization.js")
        if not os.path.isfile(js):
            fail(f"dist/{name}/visualization.js missing: run the build (yarn build:prod) first. "
                 "A .js/.jsx entry that does not match the project's --entry is skipped by the build "
                 "with only a warning")
        config = json.load(open(cfg, encoding="utf-8"))
        out.append((name, config, js))
    if not out:
        fail("no visualizations/<viz>/config.json found")
    return out


def main():
    ap = argparse.ArgumentParser(description="Package a Splunk app with Studio visualizations.")
    ap.add_argument("--app-dir", required=True)
    ap.add_argument("--project")
    ap.add_argument("--out", default="dist")
    ap.add_argument("--build", help="build number (default: epoch seconds)")
    a = ap.parse_args()

    app_conf_path = os.path.join(a.app_dir, "default", "app.conf")
    if not os.path.isfile(app_conf_path) and a.project and \
            os.path.isfile(os.path.join(a.project, "package", "app", "app.conf")):
        app_conf_path = os.path.join(a.project, "package", "app", "app.conf")
    if not os.path.isfile(app_conf_path):
        fail("no default/app.conf in --app-dir (nor package/app/app.conf in --project)")
    conf = parse_conf(open(app_conf_path, encoding="utf-8").read())
    app_id = conf.get("package", {}).get("id") or conf.get("id", {}).get("name")
    version = conf.get("id", {}).get("version") or conf.get("launcher", {}).get("version") or "0.0.0"
    if not app_id or not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9_.]*[A-Za-z0-9])?", app_id):
        fail(f"invalid or missing [package] id in {app_conf_path}")
    lv = conf.get("launcher", {}).get("version")
    if lv and lv != version:
        fail(f"[id] version {version} and [launcher] version {lv} differ; make them equal")

    stage_root = os.path.join(a.out, "stage")
    stage = os.path.join(stage_root, app_id)
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)
    copy_tree(a.app_dir, stage)
    os.makedirs(os.path.join(stage, "default"), exist_ok=True)
    staged_conf = os.path.join(stage, "default", "app.conf")
    if not os.path.isfile(staged_conf):
        shutil.copy2(app_conf_path, staged_conf)
    build = a.build or str(int(time.time()))
    text = open(staged_conf, encoding="utf-8").read()
    text = re.sub(r"<@-?\s*buildNumber\s*@>", build, text)
    with open(staged_conf, "w", encoding="utf-8") as fh:
        fh.write(text)

    report = {"app_id": app_id, "version": version, "build": build, "visualizations": [], "changes": []}
    if a.project:
        vizs = collect_vizs(a.project)
        viz_conf, meta = {}, {}
        for name, config, js in vizs:
            dest = os.path.join(stage, "appserver", "static", "visualizations", name)
            os.makedirs(dest, exist_ok=True)
            shutil.copy2(js, os.path.join(dest, "visualization.js"))
            with open(os.path.join(dest, "config.json"), "w", encoding="utf-8") as fh:
                json.dump(config, fh, indent=2)
            inner = config.get("config", {})
            viz_conf[name] = {"label": inner.get("name") or config.get("label") or name,
                              "description": (inner.get("description") or config.get("description") or "")
                              .replace("\n", " "),
                              "framework_type": "studio_visualization"}
            meta[f"visualizations/{name}"] = {"export": "system"}
            report["visualizations"].append({"name": name, "type_in_dashboards": f"{app_id}.{name}"})
        report["changes"] += ["visualizations.conf " + s for s in
                              append_stanzas(os.path.join(stage, "default", "visualizations.conf"), viz_conf)]
        report["changes"] += ["default.meta " + s for s in
                              append_stanzas(os.path.join(stage, "metadata", "default.meta"), meta)]
        vconf = parse_conf(open(os.path.join(stage, "default", "visualizations.conf"), encoding="utf-8").read())
        for name, _, _ in vizs:
            if vconf.get(name, {}).get("framework_type") != "studio_visualization":
                report["changes"].append(f"WARNING [{name}] in visualizations.conf has framework_type "
                                         f"{vconf[name].get('framework_type', '(unset: legacy)')}: Studio "
                                         "will not offer it")

    manifest = os.path.join(stage, "app.manifest")
    if not os.path.isfile(manifest):
        launcher = conf.get("launcher", {})
        with open(manifest, "w", encoding="utf-8") as fh:
            json.dump({
                "schemaVersion": "2.0.0",
                "info": {
                    "title": conf.get("ui", {}).get("label", app_id),
                    "id": {"group": None, "name": app_id, "version": version},
                    "author": [{"name": launcher.get("author", ""), "email": None, "company": None}],
                    "releaseDate": None,
                    "description": launcher.get("description", ""),
                    "classification": {"intendedAudience": None, "categories": [], "developmentStatus": None},
                    "commonInformationModels": None,
                    "license": {"name": None, "text": None, "uri": None},
                    "privacyPolicy": {"name": None, "text": None, "uri": None},
                    "releaseNotes": {"name": None, "text": None, "uri": None},
                },
                "dependencies": None, "tasks": None, "inputGroups": None, "incompatibleApps": None,
                "platformRequirements": None,
                "supportedDeployments": ["_standalone", "_distributed", "_search_head_clustering"],
                "targetWorkloads": ["_search_heads"],
            }, fh, indent=2)
        report["changes"].append("app.manifest generated")

    os.makedirs(a.out, exist_ok=True)
    archive = os.path.join(a.out, f"{app_id}-{version}.tar.gz")

    def normalise(ti):
        ti.uid = ti.gid = 0
        ti.uname = ti.gname = ""
        ti.mode = 0o755 if ti.isdir() or (ti.name.split("/")[1:2] == ["bin"] and ti.isfile()) else 0o644
        return ti

    with tarfile.open(archive, "w:gz") as tar:
        tar.add(stage, arcname=app_id, filter=normalise)
    report["archive"] = archive
    report["staged"] = stage
    report["next"] = f"python3 check_app.py {archive}"
    json.dump(report, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
