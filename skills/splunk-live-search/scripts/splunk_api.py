#!/usr/bin/env python3
"""
Read-only client for the Splunk REST API. Python standard library only.

Runs bounded SPL searches and GET calls against splunkd (port 8089) and prints
compact JSON. It never writes to Splunk: every search goes through a read-only
guard, REST access is GET-only, and the search jobs it creates are deleted when
it is done with them.

Connection settings come from environment variables, optionally loaded from a
KEY=VALUE file given with --env-file or SPLUNK_ENV_FILE:

    SPLUNK_URL         https://host:8089            (default https://127.0.0.1:8089)
    SPLUNK_TOKEN       bearer token                  (preferred)
    SPLUNK_USERNAME    } used only when no token is set
    SPLUNK_PASSWORD    }
    SPLUNK_VERIFY_TLS  true | false | /path/to/ca.pem (default true)
    SPLUNK_APP         app context for searches      (default search)

Credentials are never accepted on the command line and never printed.

Commands:
    check                      connectivity, identity, version, search capability
    parse   "<spl>"            syntax check and macro expansion, nothing runs
    search  "<spl>" --earliest -24h@h [--latest now] [--max-results 100] ...
    rest    /services/...      GET a REST endpoint, secrets masked

Exit codes: 0 ok, 2 refused or bad usage, 3 authentication or permission,
4 connection or TLS, 5 Splunk-side error, 6 timeout.
"""

import argparse
import base64
import json
import os
import re
import signal
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

VERSION = "1.0.0"

# ---------------------------------------------------------------------------
# Errors and output
# ---------------------------------------------------------------------------

class ApiError(Exception):
    def __init__(self, message, code=5, detail=None):
        super().__init__(message)
        self.code = code
        self.detail = detail


def emit(obj):
    json.dump(obj, sys.stdout, indent=1, ensure_ascii=False, default=str)
    sys.stdout.write("\n")


def fail(message, code, detail=None):
    out = {"error": message, "exit_code": code}
    if detail:
        out["detail"] = detail
    json.dump(out, sys.stderr, indent=1, ensure_ascii=False)
    sys.stderr.write("\n")
    sys.exit(code)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def load_env_file(path):
    """Fill os.environ from a KEY=VALUE file without overriding variables already set."""
    try:
        st = os.stat(path)
    except OSError as e:
        raise ApiError(f"cannot read env file {path}: {e.strerror}", 2)
    if os.name == "posix" and st.st_mode & 0o077:
        sys.stderr.write(f"warning: {path} is readable by other users; chmod 600 it\n")
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip().removeprefix("export ").strip()
            value = value.strip().strip('"').strip("'")
            os.environ.setdefault(key, value)


def ssl_context():
    raw = os.environ.get("SPLUNK_VERIFY_TLS", "true").strip()
    if raw.lower() in ("false", "0", "no", "off"):
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx
    if raw.lower() in ("true", "1", "yes", "on", ""):
        return ssl.create_default_context()
    return ssl.create_default_context(cafile=raw)


# ---------------------------------------------------------------------------
# HTTP client
# ---------------------------------------------------------------------------

SECRET_KEY = re.compile(r"(passw|secret|token|api[_-]?key|private[_-]?key|session[_-]?key|credential|auth)", re.I)
# Keys that match SECRET_KEY by name but are harmless metadata.
SECRET_KEY_ALLOW = {"authentication_type", "auth_type", "tokens_auth", "authorize", "requireClientCert"}


class Splunk:
    def __init__(self, timeout=60):
        self.base = os.environ.get("SPLUNK_URL", "https://127.0.0.1:8089").rstrip("/")
        if not re.match(r"^https?://", self.base):
            raise ApiError("SPLUNK_URL must start with https:// (or http://)", 2)
        self.timeout = timeout
        self.ctx = ssl_context()
        token = os.environ.get("SPLUNK_TOKEN", "").strip()
        user = os.environ.get("SPLUNK_USERNAME", "").strip()
        pwd = os.environ.get("SPLUNK_PASSWORD", "")
        if token:
            self.auth = f"Bearer {token}"
            self.auth_kind = "token"
        elif user and pwd:
            self.auth = "Basic " + base64.b64encode(f"{user}:{pwd}".encode()).decode()
            self.auth_kind = "basic"
        else:
            raise ApiError(
                "no credentials: set SPLUNK_TOKEN (or SPLUNK_USERNAME and SPLUNK_PASSWORD) "
                "in the environment or in an env file passed with --env-file", 3)

    def request(self, method, path, params=None, data=None):
        url = self.base + path
        query = {"output_mode": "json"}
        if params:
            query.update(params)
        body = None
        if method == "GET" or method == "DELETE":
            url += "?" + urllib.parse.urlencode(query, doseq=True)
        else:
            payload = dict(query)
            payload.update(data or {})
            body = urllib.parse.urlencode(payload, doseq=True).encode()
        req = urllib.request.Request(url, data=body, method=method)
        req.add_header("Authorization", self.auth)
        req.add_header("User-Agent", f"splunk-live-search/{VERSION}")
        if body is not None:
            req.add_header("Content-Type", "application/x-www-form-urlencoded")
        try:
            with urllib.request.urlopen(req, context=self.ctx, timeout=self.timeout) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raw = e.read()
            msgs = splunk_messages(raw)
            if e.code == 401:
                raise ApiError("authentication failed (401): token or password rejected", 3, msgs)
            if e.code == 403:
                raise ApiError(f"forbidden (403) on {path}: the role lacks a capability for this endpoint", 3, msgs)
            if e.code == 404:
                raise ApiError(f"not found (404): {path}", 5, msgs)
            raise ApiError(f"HTTP {e.code} on {path}", 5, msgs)
        except ssl.SSLError as e:
            raise ApiError(
                f"TLS error: {e.reason if hasattr(e, 'reason') else e}. For a self-signed "
                "certificate, set SPLUNK_VERIFY_TLS to the CA file, or to false on a lab instance", 4)
        except urllib.error.URLError as e:
            reason = e.reason
            if isinstance(reason, ssl.SSLError):
                raise ApiError(
                    f"TLS error: {reason}. For a self-signed certificate, set SPLUNK_VERIFY_TLS "
                    "to the CA file, or to false on a lab instance", 4)
            raise ApiError(f"cannot reach {self.base}: {reason}", 4)
        except TimeoutError:
            raise ApiError(f"request to {path} timed out after {self.timeout}s", 6)
        if not raw:
            return {}
        try:
            return json.loads(raw)
        except ValueError:
            return {"_text": raw.decode("utf-8", "replace")}

    def get(self, path, params=None):
        return self.request("GET", path, params=params)

    def post(self, path, data=None):
        return self.request("POST", path, data=data)

    def delete(self, path):
        return self.request("DELETE", path)


def splunk_messages(raw):
    try:
        doc = json.loads(raw)
    except (ValueError, TypeError):
        text = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
        found = re.findall(r'<msg type="(\w+)">(.*?)</msg>', text, re.S)
        return [f"{t}: {m.strip()}" for t, m in found] or None
    return [f"{m.get('type')}: {m.get('text')}" for m in doc.get("messages", [])] or None


def mask(obj):
    """Replace values of secret-looking keys, recursively."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if SECRET_KEY.search(str(k)) and k not in SECRET_KEY_ALLOW and v not in (None, "", [], {}):
                out[k] = "***masked***"
            else:
                out[k] = mask(v)
        return out
    if isinstance(obj, list):
        return [mask(v) for v in obj]
    return obj


def clip(value, limit):
    if limit and isinstance(value, str) and len(value) > limit:
        return value[:limit] + f"...[+{len(value) - limit} chars]"
    if isinstance(value, list):
        return [clip(v, limit) for v in value]
    return value


# ---------------------------------------------------------------------------
# Read-only guard
# ---------------------------------------------------------------------------

# Commands that write, delete, send, or execute something outside the search.
WRITE_COMMANDS = {
    "delete", "collect", "summaryindex", "tscollect", "mcollect", "meventcollect",
    "outputlookup", "outputcsv", "outputtext", "outputtelemetry", "dump",
    "sendemail", "sendalert", "sendresults", "script", "run", "runshellscript",
    "deletemodel", "crawl", "dbxoutput", "dbxquery", "ldapmodify", "stash",
}
# Commands whose effective SPL is hidden from this guard (stored or templated).
OPAQUE_COMMANDS = {"map", "savedsearch"}
SENSITIVE_PATHS = re.compile(r"storage/passwords|conf-passwords|/passwords\b|authentication/users/[^/]+/tokens", re.I)


def strip_literals(spl):
    """Blank out quoted strings and ```comments``` so their content is not read as commands."""
    spl = re.sub(r"```.*?```", " ", spl, flags=re.S)
    out, i, n = [], 0, len(spl)
    while i < n:
        c = spl[i]
        if c == '"':
            j = i + 1
            while j < n and spl[j] != '"':
                j += 2 if spl[j] == "\\" else 1
            out.append('""')
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def command_names(spl):
    bare = strip_literals(spl)
    return [m.lower() for m in re.findall(r"(?:^|\||\[)\s*([A-Za-z_][\w]*)", bare)]


def guard(spl, allow_all_time=False, earliest=None):
    """Return a list of reasons to refuse; empty list means the SPL may run."""
    reasons = []
    names = command_names(spl)
    for name in sorted(set(names) & WRITE_COMMANDS):
        reasons.append(f"'{name}' writes, deletes, sends or executes outside the search")
    for name in sorted(set(names) & OPAQUE_COMMANDS):
        reasons.append(
            f"'{name}' runs SPL this guard cannot see; inline the underlying search "
            "(fetch a saved search with: rest /servicesNS/-/-/saved/searches/<name>)")
    bare = strip_literals(spl).lower()
    if re.search(r"\|\s*fit\b[^|]*\binto\b", bare):
        reasons.append("'fit ... into' saves a model (a write); drop 'into' or use 'apply'")
    if SENSITIVE_PATHS.search(spl):
        reasons.append("the search reads a credential endpoint (storage/passwords or tokens)")
    if re.search(r"(?:^|\s)earliest\s*=\s*\"?rt", bare) or (earliest or "").startswith("rt"):
        reasons.append("real-time searches are refused; use a historical window")
    if earliest is not None and not allow_all_time and earliest.strip() in ("0", "", "all", "alltime"):
        reasons.append("all-time search refused; bound --earliest or pass --allow-all-time")
    return reasons


def parser_expand(sp, spl, app_path):
    """Ask splunkd to parse the SPL (macros expanded, nothing executed)."""
    doc = sp.post(f"{app_path}/search/parser", data={"q": normalise(spl), "parse_only": "true"})
    cmds = doc.get("commands") or []
    names = [str(c.get("command", "")).lower() for c in cmds if isinstance(c, dict)]
    expanded = " | ".join(
        f"{c.get('command', '')} {c.get('rawargs', c.get('args', ''))}".strip()
        for c in cmds if isinstance(c, dict))
    return names, expanded, doc


def normalise(spl):
    s = spl.strip()
    if not s.startswith("|") and not re.match(r"(?i)^search\b", s):
        s = "search " + s
    return s


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

def context(sp):
    doc = sp.get("/services/authentication/current-context")
    content = (doc.get("entry") or [{}])[0].get("content", {})
    return content


def app_namespace(sp, app):
    user = context(sp).get("username") or "nobody"
    return f"/servicesNS/{urllib.parse.quote(user, safe='')}/{urllib.parse.quote(app, safe='')}", user


def cmd_check(sp, args):
    info = (sp.get("/services/server/info").get("entry") or [{}])[0].get("content", {})
    ctx = context(sp)
    caps = set(ctx.get("capabilities") or [])
    emit({
        "url": sp.base,
        "auth": sp.auth_kind,
        "splunk_version": info.get("version"),
        "server_name": info.get("serverName"),
        "product": info.get("product_type") or info.get("productType"),
        "server_roles": info.get("server_roles"),
        "user": ctx.get("username"),
        "roles": ctx.get("roles"),
        "can_search": "search" in caps,
        "notable_capabilities": sorted(c for c in caps if c in {
            "admin_all_objects", "delete_by_keyword", "edit_tokens_own", "list_storage_passwords",
            "rtsearch", "schedule_search", "run_collect", "run_mcollect"}),
    })


def cmd_parse(sp, args):
    spl = args.spl
    reasons = guard(spl)
    ns, _ = app_namespace(sp, args.app)
    names, expanded, doc = parser_expand(sp, spl, ns)
    reasons += [f"after macro expansion: {r}" for r in guard(expanded) if r not in reasons]
    emit({
        "valid": True,
        "commands": names,
        "expanded": clip(expanded, 2000),
        "read_only": not reasons,
        "refusal_reasons": reasons,
        "messages": splunk_messages(json.dumps(doc).encode()),
    })


def cmd_search(sp, args):
    spl = args.spl  # already read and passed guard() in main()
    if args.max_results < 1 or args.max_results > 10000:
        fail("--max-results must be between 1 and 10000", 2)

    ns, user = app_namespace(sp, args.app)
    if "`" in strip_literals(spl):
        try:
            names, expanded, _ = parser_expand(sp, spl, ns)
        except ApiError as e:
            fail("the SPL contains macros and splunkd could not expand them for review", 2,
                 [str(e)] + (e.detail or []))
        later = guard(expanded)
        if later or "`" in strip_literals(expanded):
            fail("search refused after macro expansion", 2,
                 later or ["a macro could not be expanded; inline it"])

    job = sp.post(f"{ns}/search/jobs", data={
        "search": normalise(spl),
        "earliest_time": args.earliest,
        "latest_time": args.latest,
        "exec_mode": "normal",
        "auto_cancel": str(args.timeout + 60),
        "timeout": "120",
    })
    sid = job.get("sid")
    if not sid:
        fail("splunkd did not return a search id", 5, splunk_messages(json.dumps(job).encode()))
    job_path = f"{ns}/search/jobs/{urllib.parse.quote(sid, safe='')}"

    def cleanup(*_):
        if not args.keep_job:
            try:
                sp.delete(job_path)
            except ApiError:
                pass

    def on_interrupt(signum, frame):
        cleanup()
        fail("interrupted; search job cancelled", 6)

    signal.signal(signal.SIGINT, on_interrupt)
    signal.signal(signal.SIGTERM, on_interrupt)

    finalized_by_us = False
    deadline = time.monotonic() + args.timeout
    delay = 0.5
    content = {}
    try:
        while True:
            status = sp.get(job_path)
            content = (status.get("entry") or [{}])[0].get("content", {})
            if content.get("isDone"):
                break
            if content.get("isFailed"):
                break
            if time.monotonic() > deadline:
                if not finalized_by_us:
                    sp.post(f"{job_path}/control", data={"action": "finalize"})
                    finalized_by_us = True
                    deadline = time.monotonic() + 15
                else:
                    cleanup()
                    fail(f"search did not finish within {args.timeout}s even after finalize", 6, [sid])
            time.sleep(delay)
            delay = min(delay * 1.5, 3)

        job_msgs = [f"{m.get('type')}: {m.get('text')}" for m in content.get("messages", []) or []
                    if isinstance(m, dict)]
        if content.get("isFailed"):
            cleanup()
            fail("the search failed in Splunk", 5, job_msgs or None)

        res = sp.get(f"{job_path}/results", params={"count": args.max_results, "offset": 0})
        rows = res.get("results", []) or []
        res_msgs = [f"{m.get('type')}: {m.get('text')}" for m in res.get("messages", []) or []]
    finally:
        cleanup()

    keep = [f.strip() for f in args.fields.split(",")] if args.fields else None
    compact = []
    for row in rows:
        out = {}
        for k, v in row.items():
            if keep is not None and k not in keep:
                continue
            if keep is None and k.startswith("_") and k not in ("_time", "_raw") or k.startswith("__"):
                continue
            out[k] = clip(v, args.max_chars)
        compact.append(out)

    result_count = int(content.get("resultCount") or 0)
    meta = {
        "status": "finalized" if finalized_by_us else "done",
        "sid": sid if args.keep_job else None,
        "user": user,
        "app": args.app,
        "search": normalise(spl),
        "earliest": args.earliest,
        "latest": args.latest,
        "result_count": result_count,
        "returned": len(compact),
        "truncated": result_count > len(compact) or finalized_by_us,
        "event_count": content.get("eventCount"),
        "scan_count": content.get("scanCount"),
        "run_duration_s": round(float(content.get("runDuration") or 0), 3),
        "messages": (job_msgs + res_msgs) or None,
    }
    if args.format == "table":
        print_table(meta, compact)
    else:
        meta["results"] = compact
        emit(meta)


def print_table(meta, rows):
    head = {k: v for k, v in meta.items() if k not in ("search",) and v is not None}
    print("# " + json.dumps(head, ensure_ascii=False))
    if not rows:
        print("(no results)")
        return
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    def cell(v):
        if isinstance(v, list):
            v = " | ".join(map(str, v))
        return str(v).replace("\t", " ").replace("\n", "\\n")
    print("\t".join(cols))
    for r in rows:
        print("\t".join(cell(r.get(c, "")) for c in cols))


def cmd_rest(sp, args):
    path = args.path if args.path.startswith("/") else "/" + args.path
    if not re.match(r"^/services(NS)?/", path):
        fail("path must start with /services/ or /servicesNS/", 2)
    if SENSITIVE_PATHS.search(path):
        fail("credential endpoints are refused (storage/passwords, tokens)", 2)
    if re.search(r"/search/jobs/[^/]+/control|/_reload|/disable|/enable|/restart", path):
        fail("action endpoints are refused; this command only reads", 2)
    params = {"count": args.count}
    for p in args.param or []:
        if "=" not in p:
            fail(f"--param expects key=value, got {p!r}", 2)
        k, _, v = p.partition("=")
        params[k] = v
    doc = sp.get(path, params=params)
    keep = [f.strip() for f in args.fields.split(",")] if args.fields else None
    limit = 0 if args.full else args.max_chars
    entries = []
    for e in doc.get("entry", []) or []:
        content = e.get("content", {}) or {}
        if keep is not None:
            content = {k: v for k, v in content.items() if k in keep}
        else:
            content = {k: v for k, v in content.items() if not k.startswith("eai:") or k == "eai:data"}
        acl = e.get("acl", {}) or {}
        entries.append({
            "name": e.get("name"),
            "app": acl.get("app"),
            "owner": acl.get("owner"),
            "sharing": acl.get("sharing"),
            "content": {k: clip(v, limit) for k, v in mask(content).items()},
        })
    paging = doc.get("paging", {}) or {}
    out = {"path": path, "total": paging.get("total"), "returned": len(entries), "entries": entries}
    if "entry" not in doc:
        out = {"path": path, "body": mask(doc)}
    emit(out)


def read_spl(value):
    if value == "-":
        return sys.stdin.read()
    if value.startswith("@"):
        with open(value[1:], encoding="utf-8") as fh:
            return fh.read()
    return value


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Read-only Splunk REST client (stdlib only).")
    ap.add_argument("--env-file", default=os.environ.get("SPLUNK_ENV_FILE"),
                    help="KEY=VALUE file with SPLUNK_* settings (chmod 600)")
    ap.add_argument("--http-timeout", type=int, default=60, help="per-request timeout, seconds")
    sub = ap.add_subparsers(dest="cmd", required=True)

    sub.add_parser("check", help="connectivity, identity, version")

    p = sub.add_parser("parse", help="syntax check and macro expansion; nothing runs")
    p.add_argument("spl", help="SPL text, @file, or - for stdin")
    p.add_argument("--app", default=os.environ.get("SPLUNK_APP", "search"))

    s = sub.add_parser("search", help="run a bounded read-only search")
    s.add_argument("spl", help="SPL text, @file, or - for stdin")
    s.add_argument("--earliest", required=True, help="e.g. -24h@h (required)")
    s.add_argument("--latest", default="now")
    s.add_argument("--max-results", type=int, default=100)
    s.add_argument("--timeout", type=int, default=120, help="seconds before the job is finalized")
    s.add_argument("--fields", help="comma-separated fields to keep (default: all but internal)")
    s.add_argument("--max-chars", type=int, default=300, help="truncate long values (0 = never)")
    s.add_argument("--format", choices=("json", "table"), default="json")
    s.add_argument("--app", default=os.environ.get("SPLUNK_APP", "search"),
                   help="app context: decides which macros, lookups and eventtypes resolve")
    s.add_argument("--allow-all-time", action="store_true")
    s.add_argument("--keep-job", action="store_true", help="do not delete the job (prints its sid)")

    r = sub.add_parser("rest", help="GET a REST endpoint (secrets masked)")
    r.add_argument("path", help="/services/... or /servicesNS/<owner>/<app>/...")
    r.add_argument("--param", action="append", help="query parameter key=value (repeatable)")
    r.add_argument("--count", type=int, default=30)
    r.add_argument("--fields", help="comma-separated content keys to keep")
    r.add_argument("--max-chars", type=int, default=500)
    r.add_argument("--full", action="store_true", help="do not truncate values")

    # "--earliest -24h" would be read as an unknown option: glue time values to their flag.
    argv, i = [], 1
    while i < len(sys.argv):
        a = sys.argv[i]
        if a in ("--earliest", "--latest") and i + 1 < len(sys.argv):
            argv.append(f"{a}={sys.argv[i + 1]}")
            i += 2
            continue
        argv.append(a)
        i += 1
    args = ap.parse_args(argv)
    try:
        if args.cmd in ("search", "parse"):
            args.spl = read_spl(args.spl)  # read once: stdin cannot be read twice
        if args.cmd == "search":
            reasons = guard(args.spl, args.allow_all_time, args.earliest)
            if reasons:
                fail("search refused by the read-only guard", 2, reasons)
        if args.env_file:
            load_env_file(os.path.expanduser(args.env_file))
        sp = Splunk(timeout=args.http_timeout)
        {"check": cmd_check, "parse": cmd_parse, "search": cmd_search, "rest": cmd_rest}[args.cmd](sp, args)
    except ApiError as e:
        fail(str(e), e.code, e.detail)


if __name__ == "__main__":
    main()
