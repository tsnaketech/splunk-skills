#!/usr/bin/env python3
"""
Static checks for a Splunk app with custom visualizations and/or a setup page.

Standard library only. Catches the mistakes that make an app install fine and then
misbehave: a viz that never appears in Studio, a setup page that is never shown,
a secret in a .conf file. It does not replace Splunk AppInspect; run both.

Usage:
    python3 check_app.py ./my_app
    python3 check_app.py dist/my_app-1.0.0.tar.gz

Exit codes: 0 no errors, 1 errors, 2 unreadable input.
"""

import json
import os
import re
import sys
import tarfile
import tempfile
import xml.etree.ElementTree as ET

SECRET_KEY = re.compile(r"(^|_)(password|passwd|secret|token|api_?key|private_?key|client_?secret)$", re.I)
HTML_ENTITY = re.compile(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9A-Fa-f]+;)[A-Za-z]+;")


def parse_conf(path):
    """Stanzas -> {key: value}; joins backslash-continued lines so SPL with '=' is not read as keys."""
    out, cur, pending = {}, None, ""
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


class Check:
    def __init__(self, root):
        self.root = root
        self.errors, self.warnings, self.info = [], [], []

    def p(self, *parts):
        return os.path.join(self.root, *parts)

    def conf(self, name):
        path = self.p("default", name)
        return parse_conf(path) if os.path.isfile(path) else {}

    def run(self):
        if os.path.isdir(self.p("local")):
            self.errors.append("local/ is present: it must not ship in a package (it overrides users' settings)")
        if os.path.isfile(self.p("metadata", "local.meta")):
            self.errors.append("metadata/local.meta is present: remove it from the package")
        app = self.conf("app.conf")
        self.check_identity(app)
        self.check_setup(app)
        self.check_vizs()
        self.check_meta()
        self.check_files()

    def check_identity(self, app):
        pkg_id = app.get("package", {}).get("id")
        folder = os.path.basename(os.path.normpath(self.root))
        if not pkg_id:
            self.errors.append("app.conf: [package] id missing")
        elif pkg_id != folder:
            self.errors.append(f"app.conf: [package] id '{pkg_id}' differs from the folder name '{folder}'")
        if app.get("id", {}).get("name") and app["id"]["name"] != pkg_id:
            self.errors.append("app.conf: [id] name differs from [package] id")
        v1, v2 = app.get("id", {}).get("version"), app.get("launcher", {}).get("version")
        if not v1:
            self.warnings.append("app.conf: [id] version missing")
        elif v2 and v1 != v2:
            self.errors.append(f"app.conf: [id] version {v1} != [launcher] version {v2}")
        if v1 and not re.fullmatch(r"\d+\.\d+\.\d+([-+][0-9A-Za-z.-]+)?", v1):
            self.warnings.append(f"app.conf: version {v1} is not semantic (x.y.z)")
        build = app.get("install", {}).get("build", "")
        if "<@" in build:
            self.errors.append("app.conf: build is still the template placeholder; package with "
                               "package_app.py or yarn package, do not install the source tree")
        if not os.path.isfile(self.p("README.md")):
            self.warnings.append("README.md missing at the app root (generate it with app_readme.py)")
        if os.path.isfile(self.p("README")):
            self.errors.append("README is a file: README/ must be a folder (it holds the .conf.spec files)")
        if not os.path.isfile(self.p("app.manifest")):
            self.warnings.append("app.manifest missing (AppInspect and Splunk Cloud vetting expect it)")

    def check_setup(self, app):
        if os.path.isfile(self.p("default", "setup.xml")):
            self.errors.append("default/setup.xml: deprecated, not supported on Splunk Cloud or search head "
                               "clusters, fails Cloud vetting; use a setup view ([ui] setup_view)")
        view = app.get("ui", {}).get("setup_view")
        if not view:
            return
        vpath = self.p("default", "data", "ui", "views", f"{view}.xml")
        if not os.path.isfile(vpath):
            self.errors.append(f"app.conf: setup_view = {view} but default/data/ui/views/{view}.xml is missing")
        else:
            xml = open(vpath, encoding="utf-8").read()
            m = re.search(r'\bscript="([^"]+)"', xml)
            if m and not os.path.isfile(self.p("appserver", "static", m.group(1))):
                self.errors.append(f"setup view loads script {m.group(1)} which is not in appserver/static/")
            if m:
                js = open(self.p("appserver", "static", m.group(1)), encoding="utf-8").read() \
                    if os.path.isfile(self.p("appserver", "static", m.group(1))) else ""
                if re.search(r"is_configured[^\n]{0,80}(return|window\.location)", js):
                    self.warnings.append("setup script seems to skip saving when is_configured is set: "
                                         "reopening Set up would then silently discard new values")
                if re.search(r"console\.log\([^)]*(password|secret|token)", js, re.I):
                    self.errors.append("setup script logs something named password/secret/token")
                for conf_file in set(re.findall(r"configs/conf-([A-Za-z0-9_]+)", js)) - {"app"}:
                    if f"reload.{conf_file}" not in app.get("triggers", {}):
                        self.warnings.append(f"app.conf: [triggers] reload.{conf_file} = simple missing "
                                             "(the setup page writes that file)")
                    if not os.path.isfile(self.p("README", f"{conf_file}.conf.spec")):
                        self.warnings.append(f"README/{conf_file}.conf.spec missing")
        if app.get("install", {}).get("is_configured") not in ("0", "false", "False", None):
            self.warnings.append("app.conf: [install] is_configured is not 0: the setup page will not open "
                                 "on first launch")
        elif app.get("install", {}).get("is_configured") is None:
            self.warnings.append("app.conf: [install] is_configured unset; set it to 0 so setup opens first")

    def check_vizs(self):
        vconf = self.conf("visualizations.conf")
        vdir = self.p("appserver", "static", "visualizations")
        dirs = sorted(d for d in os.listdir(vdir) if os.path.isdir(os.path.join(vdir, d))) \
            if os.path.isdir(vdir) else []
        meta = parse_conf(self.p("metadata", "default.meta")) if os.path.isfile(self.p("metadata", "default.meta")) else {}
        for name in dirs:
            files = set(os.listdir(os.path.join(vdir, name)))
            stanza = vconf.get(name)
            if stanza is None:
                self.errors.append(f"visualization {name}: no [{name}] stanza in default/visualizations.conf")
                continue
            ftype = stanza.get("framework_type", "legacy_visualization")
            if ftype == "studio_visualization":
                if "visualization.js" not in files or "config.json" not in files:
                    self.errors.append(f"visualization {name}: studio_visualization needs visualization.js "
                                       "and config.json")
                else:
                    self.check_config_json(name, os.path.join(vdir, name, "config.json"))
            else:
                self.info.append(f"visualization {name}: legacy framework (classic Simple XML only, "
                                 "not available in Dashboard Studio)")
                if "visualization.js" not in files:
                    self.errors.append(f"visualization {name}: visualization.js missing")
                if "formatter.html" not in files:
                    self.warnings.append(f"visualization {name}: no formatter.html (no format menu)")
            if not stanza.get("label"):
                self.warnings.append(f"visualizations.conf [{name}]: label missing")
            exp = meta.get(f"visualizations/{name}", {}).get("export") or meta.get("visualizations", {}).get("export") \
                or meta.get("", {}).get("export")
            if exp != "system":
                self.warnings.append(f"default.meta: [visualizations/{name}] export = system missing: the viz is "
                                     "only offered in dashboards of this app")
        for name in vconf:
            if name not in dirs and not vconf[name].get("disabled") in ("1", "true"):
                self.errors.append(f"visualizations.conf [{name}] has no appserver/static/visualizations/{name}/")

    def check_config_json(self, name, path):
        try:
            cfg = json.load(open(path, encoding="utf-8"))
        except ValueError as e:
            self.errors.append(f"visualization {name}: config.json is not valid JSON ({e})")
            return
        inner = cfg.get("config", {})
        if not inner.get("name"):
            self.warnings.append(f"visualization {name}: config.name missing (shown in the viz picker)")
        if cfg.get("showDrilldown") and not cfg.get("hasEventHandlers"):
            self.warnings.append(f"visualization {name}: showDrilldown without hasEventHandlers: the "
                                 "Interactions panel stays empty")
        for section in inner.get("editorConfig", []) or []:
            for row in section.get("layout", []) or []:
                for w in row:
                    if w.get("editor") == "editor.select" and "values" not in (w.get("editorProps") or {}):
                        self.errors.append(f"visualization {name}: editor.select for '{w.get('option')}' needs "
                                           "editorProps.values (not items)")
                    opt = w.get("option")
                    if opt and opt not in (inner.get("optionsSchema") or {}):
                        self.warnings.append(f"visualization {name}: editor option '{opt}' not in optionsSchema")

    def check_meta(self):
        path = self.p("metadata", "default.meta")
        if not os.path.isfile(path):
            self.warnings.append("metadata/default.meta missing")
            return
        for stanza, kv in parse_conf(path).items():
            acc = kv.get("access", "")
            if "write" in acc and "admin" in acc and "sc_admin" not in acc:
                self.warnings.append(f"default.meta [{stanza}]: write lists admin but not sc_admin "
                                     "(sc_admin is the administrator role on Splunk Cloud)")

    def check_files(self):
        artefacts = []
        for root, _, files in os.walk(self.root):
            for f in files:
                path = os.path.join(root, f)
                rel = os.path.relpath(path, self.root)
                if f.endswith(".conf") and rel.split(os.sep)[0] == "default":
                    for stanza, kv in parse_conf(path).items():
                        for k, v in kv.items():
                            if SECRET_KEY.search(k) and v and not v.startswith("$") and f != "passwords.conf":
                                self.errors.append(f"{rel} [{stanza}] {k} has a value: secrets belong in "
                                                   "storage/passwords, never in a shipped .conf")
                    if f == "passwords.conf":
                        self.errors.append(f"{rel}: never ship passwords.conf")
                elif f.endswith(".xml"):
                    text = open(path, encoding="utf-8", errors="replace").read()
                    ent = HTML_ENTITY.search(text)
                    if ent:
                        self.errors.append(f"{rel}: HTML entity {ent.group(0)} is not valid XML; use a numeric "
                                           "reference (e.g. &#8212;)")
                        continue
                    try:
                        ET.fromstring(text.encode("utf-8"))
                    except ET.ParseError as e:
                        self.errors.append(f"{rel}: not well-formed XML ({e})")
                elif f.endswith((".pyc", ".pyo")) or f == ".DS_Store":
                    artefacts.append(rel)
        if artefacts:
            self.warnings.append(f"{len(artefacts)} build artefact(s) in the package (.pyc, .DS_Store), "
                                 f"e.g. {artefacts[0]}")


def main():
    if len(sys.argv) != 2:
        sys.stderr.write(__doc__)
        sys.exit(2)
    src = sys.argv[1]
    tmp = None
    if os.path.isfile(src):
        tmp = tempfile.TemporaryDirectory()
        try:
            with tarfile.open(src) as tar:
                for m in tar.getmembers():
                    target = os.path.realpath(os.path.join(tmp.name, m.name))
                    if not target.startswith(os.path.realpath(tmp.name) + os.sep) or m.issym() or m.islnk() \
                            or m.isdev():
                        raise tarfile.TarError(f"unsafe member {m.name!r} (path traversal, link or device)")
                if hasattr(tarfile, "data_filter"):
                    tar.extractall(tmp.name, filter="data")
                else:
                    tar.extractall(tmp.name)  # members validated above
        except (tarfile.TarError, OSError) as e:
            sys.stderr.write(f"cannot read archive: {e}\n")
            sys.exit(2)
        tops = os.listdir(tmp.name)
        if len(tops) != 1:
            sys.stderr.write("archive must contain exactly one top-level app folder\n")
            sys.exit(2)
        root = os.path.join(tmp.name, tops[0])
    elif os.path.isdir(src):
        root = src
    else:
        sys.stderr.write(f"{src}: not found\n")
        sys.exit(2)
    c = Check(root)
    c.run()
    json.dump({"app": os.path.basename(os.path.normpath(root)), "errors": c.errors, "warnings": c.warnings,
               "info": c.info, "summary": {"errors": len(c.errors), "warnings": len(c.warnings)}},
              sys.stdout, indent=1)
    print()
    sys.exit(1 if c.errors else 0)


if __name__ == "__main__":
    main()
