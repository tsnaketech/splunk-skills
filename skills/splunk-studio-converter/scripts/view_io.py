#!/usr/bin/env python3
"""
Read dashboards from Splunk and publish converted ones, through the REST API.

Standard library only. Same connection settings as splunk-live-search:
SPLUNK_URL, SPLUNK_TOKEN (or SPLUNK_USERNAME + SPLUNK_PASSWORD), SPLUNK_VERIFY_TLS,
from the environment or a KEY=VALUE file given with --env-file.

Commands:
    inventory [--app APP]                  classic vs Studio views, custom JS/CSS, panel refs
    fetch NAME [--app APP] [--out FILE]    the view's XML source
    fetch-panel NAME --app APP [--out F]   a prebuilt panel's XML (to inline <panel ref>)
    publish FILE --app APP --name NEW      create a NEW private view; dry run unless --yes

publish never overwrites: it refuses when a view with that name already exists in the
app, and it creates the view private to the authenticated user. Sharing it with the app
is a separate, explicit step (--share-app) because it makes the dashboard visible to
everyone with access to the app.

Exit codes: 0 ok, 2 refused or bad usage, 3 auth, 4 connection/TLS, 5 Splunk error.
"""

import argparse
import base64
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request


class ApiError(Exception):
    def __init__(self, msg, code=5):
        super().__init__(msg)
        self.code = code


def load_env_file(path):
    st = os.stat(path)
    if os.name == "posix" and st.st_mode & 0o077:
        sys.stderr.write(f"warning: {path} is readable by other users; chmod 600 it\n")
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                os.environ.setdefault(k.strip().removeprefix("export ").strip(), v.strip().strip("'\""))


class Client:
    def __init__(self):
        self.base = os.environ.get("SPLUNK_URL", "https://127.0.0.1:8089").rstrip("/")
        verify = os.environ.get("SPLUNK_VERIFY_TLS", "true").strip()
        if verify.lower() in ("false", "0", "no", "off"):
            self.ctx = ssl.create_default_context()
            self.ctx.check_hostname = False
            self.ctx.verify_mode = ssl.CERT_NONE
        elif verify.lower() in ("true", "1", "yes", "on", ""):
            self.ctx = ssl.create_default_context()
        else:
            self.ctx = ssl.create_default_context(cafile=verify)
        tok = os.environ.get("SPLUNK_TOKEN", "").strip()
        user, pwd = os.environ.get("SPLUNK_USERNAME", ""), os.environ.get("SPLUNK_PASSWORD", "")
        if tok:
            self.auth = f"Bearer {tok}"
        elif user and pwd:
            self.auth = "Basic " + base64.b64encode(f"{user}:{pwd}".encode()).decode()
        else:
            raise ApiError("no credentials: set SPLUNK_TOKEN (or SPLUNK_USERNAME/SPLUNK_PASSWORD), "
                           "e.g. in a file passed with --env-file", 3)

    def call(self, method, path, params=None, data=None, ok404=False):
        q = {"output_mode": "json", **(params or {})}
        url = f"{self.base}{path}?{urllib.parse.urlencode(q)}"
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Authorization", self.auth)
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=60) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code == 404 and ok404:
                return None
            try:
                msgs = [m.get("text") for m in json.loads(e.read()).get("messages", [])]
            except ValueError:
                msgs = []
            code = 3 if e.code in (401, 403) else 5
            raise ApiError(f"HTTP {e.code} on {path}: {'; '.join(filter(None, msgs)) or e.reason}", code)
        except urllib.error.URLError as e:
            raise ApiError(f"cannot reach {self.base}: {e.reason} (TLS: set SPLUNK_VERIFY_TLS to the CA file)", 4)

    def whoami(self):
        doc = self.call("GET", "/services/authentication/current-context")
        return doc["entry"][0]["content"]["username"]


def q(s):
    return urllib.parse.quote(s, safe="")


def kind_of(xml):
    head = xml[:2000]
    if re.search(r'<dashboard[^>]*\bversion="2"', head):
        return "studio"
    if re.search(r"<(dashboard|form)\b", head):
        return "classic"
    return "other"


def cmd_inventory(c, a):
    path = f"/servicesNS/-/{q(a.app) if a.app else '-'}/data/ui/views"
    params = {"count": 0}
    if a.app:
        params["search"] = f"eai:acl.app={a.app}"
    doc = c.call("GET", path, params)
    rows = []
    for e in doc.get("entry", []):
        xml = e["content"].get("eai:data", "") or ""
        k = kind_of(xml)
        if k == "other":
            continue
        rows.append({
            "name": e["name"], "app": e["acl"]["app"], "sharing": e["acl"]["sharing"],
            "owner": e["acl"]["owner"], "kind": k,
            "label": e["content"].get("label"),
            "custom_js": bool(re.search(r'\bscript="', xml[:3000])),
            "custom_css": bool(re.search(r'\bstylesheet="', xml[:3000])),
            "panel_refs": len(re.findall(r"<panel\s+ref=", xml)),
            "custom_viz": len(re.findall(r'<viz\s+type="', xml)),
        })
    summary = {"classic": sum(r["kind"] == "classic" for r in rows),
               "studio": sum(r["kind"] == "studio" for r in rows),
               "classic_with_js_or_css": sum(r["kind"] == "classic" and (r["custom_js"] or r["custom_css"])
                                             for r in rows)}
    json.dump({"summary": summary, "views": rows}, sys.stdout, indent=1)
    print()


def fetch(c, kind, name, app):
    path = f"/servicesNS/-/{q(app) if app else '-'}/data/ui/{kind}/{q(name)}"
    doc = c.call("GET", path, ok404=True)
    if not doc or not doc.get("entry"):
        raise ApiError(f"{kind[:-1]} '{name}' not found" + (f" in app {app}" if app else ""), 5)
    entries = doc["entry"]
    if len(entries) > 1:
        where = ", ".join(f"{e['acl']['app']} ({e['acl']['sharing']}, owner {e['acl']['owner']})" for e in entries)
        raise ApiError(f"'{name}' exists in several places: {where}; pass --app", 2)
    return entries[0]


def cmd_fetch(c, a, kind="views"):
    e = fetch(c, kind, a.name, a.app)
    xml = e["content"].get("eai:data", "")
    meta = {"name": e["name"], "app": e["acl"]["app"], "owner": e["acl"]["owner"],
            "sharing": e["acl"]["sharing"], "kind": kind_of(xml) if kind == "views" else "panel"}
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(xml)
        meta["written"] = a.out
        json.dump(meta, sys.stdout, indent=1)
        print()
    else:
        sys.stderr.write(json.dumps(meta) + "\n")
        sys.stdout.write(xml)


def cmd_publish(c, a):
    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.\-]*", a.name):
        raise ApiError("--name may contain letters, digits, _ . - and must not start with . or -", 2)
    xml = open(a.file, encoding="utf-8").read()
    if kind_of(xml) != "studio":
        raise ApiError(f"{a.file} is not a Studio dashboard (<dashboard version=\"2\">)", 2)
    user = c.whoami()
    existing = c.call("GET", f"/servicesNS/-/{q(a.app)}/data/ui/views/{q(a.name)}", ok404=True)
    if existing and existing.get("entry"):
        raise ApiError(f"a view named '{a.name}' already exists in {a.app}: refusing to overwrite. "
                       "Choose another --name (e.g. <name>_studio)", 2)
    plan = {"action": "create view", "url": c.base, "app": a.app, "owner": user, "name": a.name,
            "sharing": "app" if a.share_app else "user (private)", "bytes": len(xml)}
    if not a.yes:
        json.dump({"dry_run": True, "plan": plan, "next": "rerun with --yes to create it"}, sys.stdout, indent=1)
        print()
        return
    c.call("POST", f"/servicesNS/{q(user)}/{q(a.app)}/data/ui/views", data={"name": a.name, "eai:data": xml})
    if a.share_app:
        c.call("POST", f"/servicesNS/{q(user)}/{q(a.app)}/data/ui/views/{q(a.name)}/acl",
               data={"sharing": "app", "owner": user})
    plan["created"] = True
    plan["open"] = f"/app/{a.app}/{a.name}  (in Splunk Web)"
    json.dump(plan, sys.stdout, indent=1)
    print()


def main():
    ap = argparse.ArgumentParser(description="Fetch and publish Splunk dashboards via REST.")
    ap.add_argument("--env-file", default=os.environ.get("SPLUNK_ENV_FILE"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inventory")
    i.add_argument("--app")
    f = sub.add_parser("fetch")
    f.add_argument("name")
    f.add_argument("--app")
    f.add_argument("--out")
    p = sub.add_parser("fetch-panel")
    p.add_argument("name")
    p.add_argument("--app", required=True)
    p.add_argument("--out")
    u = sub.add_parser("publish")
    u.add_argument("file")
    u.add_argument("--app", required=True)
    u.add_argument("--name", required=True, help="name of the NEW view (never an existing one)")
    u.add_argument("--share-app", action="store_true", help="share with the app instead of private")
    u.add_argument("--yes", action="store_true", help="actually create it (default is a dry run)")
    a = ap.parse_args()
    try:
        if a.env_file:
            load_env_file(os.path.expanduser(a.env_file))
        c = Client()
        if a.cmd == "inventory":
            cmd_inventory(c, a)
        elif a.cmd == "fetch":
            cmd_fetch(c, a)
        elif a.cmd == "fetch-panel":
            cmd_fetch(c, a, kind="panels")
        else:
            cmd_publish(c, a)
    except ApiError as e:
        sys.stderr.write(json.dumps({"error": str(e), "exit_code": e.code}) + "\n")
        sys.exit(e.code)
    except OSError as e:
        sys.stderr.write(json.dumps({"error": str(e), "exit_code": 2}) + "\n")
        sys.exit(2)


if __name__ == "__main__":
    main()
