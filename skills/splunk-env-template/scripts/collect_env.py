#!/usr/bin/env python3
"""
Collect a Splunk environment inventory into Markdown, for filling splunk-env-<customer>.

Read-only: issues GET requests to the REST API and runs search jobs. Changes nothing.

Usage:
    export SPLUNK_TOKEN="<bearer token>"
    python collect_env.py --host https://splunk.example.com:8089 > inventory.md

    # or with username/password (prompted, never passed on the command line)
    python collect_env.py --host https://splunk.example.com:8089 --user admin

Paste the relevant sections into the reference files, then SANITIZE — see the
"Sanitizing before saving" section of COLLECT.md. This script does not remove
hostnames, IPs or usernames for you.
"""

import argparse
import getpass
import sys
import time
import urllib.parse

try:
    import requests
except ImportError:
    sys.exit("requests is required:  pip install requests")

import os
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class Splunk:
    def __init__(self, host, token=None, user=None, password=None, verify=False):
        self.host = host.rstrip("/")
        self.verify = verify
        self.session = requests.Session()
        if token:
            self.session.headers["Authorization"] = f"Bearer {token}"
        elif user:
            self.session.auth = (user, password)
        else:
            raise ValueError("need a token or a username")

    def rest(self, path, params=None):
        """GET a REST endpoint, return a list of dicts."""
        p = {"output_mode": "json", "count": 0}
        p.update(params or {})
        r = self.session.get(f"{self.host}{path}", params=p, verify=self.verify, timeout=60)
        if r.status_code == 403:
            return [{"_error": f"403 forbidden on {path} — capability missing"}]
        r.raise_for_status()
        return [dict(e.get("content", {}), title=e.get("name", "")) for e in r.json().get("entry", [])]

    def search(self, spl, earliest="-24h@h", latest="now", timeout=300):
        """Run a blocking search, return a list of result dicts."""
        if not spl.lstrip().startswith("|"):
            spl = "search " + spl
        r = self.session.post(
            f"{self.host}/services/search/jobs",
            data={"search": spl, "earliest_time": earliest, "latest_time": latest,
                  "exec_mode": "normal", "output_mode": "json"},
            verify=self.verify, timeout=60,
        )
        r.raise_for_status()
        sid = r.json()["sid"]

        deadline = time.time() + timeout
        while time.time() < deadline:
            s = self.session.get(f"{self.host}/services/search/jobs/{urllib.parse.quote(sid)}",
                                 params={"output_mode": "json"}, verify=self.verify, timeout=30)
            s.raise_for_status()
            content = s.json()["entry"][0]["content"]
            if content.get("isDone"):
                break
            time.sleep(2)
        else:
            return [{"_error": f"search timed out after {timeout}s"}]

        res = self.session.get(
            f"{self.host}/services/search/jobs/{urllib.parse.quote(sid)}/results",
            params={"output_mode": "json", "count": 0}, verify=self.verify, timeout=120,
        )
        res.raise_for_status()
        return res.json().get("results", [])


def table(rows, columns):
    """Render a list of dicts as a Markdown table."""
    if not rows:
        return "_No results._\n"
    if rows and "_error" in rows[0]:
        return f"_{rows[0]['_error']}_\n"
    out = ["| " + " | ".join(columns) + " |",
           "|" + "|".join("---" for _ in columns) + "|"]
    for row in rows:
        cells = [str(row.get(c, "")).replace("|", "\\|").replace("\n", " ")[:120] for c in columns]
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True, help="https://<splunkd>:8089")
    ap.add_argument("--user", help="username (password prompted)")
    ap.add_argument("--verify", action="store_true", help="verify TLS certificates")
    ap.add_argument("--days", type=int, default=30, help="volume window in days")
    args = ap.parse_args()

    token = os.environ.get("SPLUNK_TOKEN")
    password = None
    if not token:
        if not args.user:
            sys.exit("Set SPLUNK_TOKEN or pass --user")
        password = getpass.getpass(f"Password for {args.user}: ")

    sp = Splunk(args.host, token=token, user=args.user, password=password, verify=args.verify)
    w = sys.stdout.write

    w(f"# Splunk environment inventory\n\nCollected: {time.strftime('%Y-%m-%d %H:%M')}\n")
    w(f"Host: `{args.host}`\n\n")
    w("> **Not sanitized.** Remove hostnames, IPs and usernames before saving into a "
      "skill. See COLLECT.md.\n\n")

    w("## Platform\n\n")
    w(table(sp.rest("/services/server/info"),
            ["title", "version", "server_roles", "os_name", "numberOfCores", "physicalMemoryMB"]))

    w("\n## Apps enabled\n\n")
    apps = [a for a in sp.rest("/services/apps/local") if not a.get("disabled")]
    w(table(apps, ["title", "label", "version"]))

    w("\n## Indexes\n\n")
    idx = [i for i in sp.rest("/services/data/indexes")
           if not i.get("disabled") and not str(i.get("title", "")).startswith("_")]
    for i in idx:
        try:
            i["size_gb"] = round(float(i.get("currentDBSizeMB", 0)) / 1024, 1)
            i["retention_days"] = round(float(i.get("frozenTimePeriodInSecs", 0)) / 86400)
            i["max_gb"] = round(float(i.get("maxTotalDataSizeMB", 0)) / 1024, 1)
        except (TypeError, ValueError):
            pass
    w(table(idx, ["title", "size_gb", "max_gb", "retention_days", "totalEventCount"]))

    w("\n## Sourcetypes by index\n\n")
    w(table(sp.search(
        "| tstats count, min(_time) AS oldest, max(_time) AS newest WHERE index=* BY index, sourcetype "
        "| eval oldest=strftime(oldest,\"%F\"), newest=strftime(newest,\"%F\") | sort - count",
        earliest="-7d@d"), ["index", "sourcetype", "count", "oldest", "newest"]))

    w(f"\n## Ingest volume, last {args.days} days\n\n")
    w(table(sp.search(
        "index=_internal source=*license_usage.log type=Usage "
        "| eval gb=b/1024/1024/1024 | stats sum(gb) AS gb_total BY idx, st "
        "| eval gb_day=round(gb_total/%d,2), gb_total=round(gb_total,1) | sort - gb_total" % args.days,
        earliest=f"-{args.days}d@d"), ["idx", "st", "gb_total", "gb_day"]))

    w("\n## Macros\n\n")
    macros = [m for m in sp.rest("/servicesNS/-/-/admin/macros")
              if m.get("eai:appName") not in ("search", "splunk_monitoring_console")]
    w(table(macros, ["title", "definition", "args", "eai:appName"]))

    w("\n## Lookup definitions\n\n")
    w(table(sp.rest("/servicesNS/-/-/data/transforms/lookups"),
            ["title", "filename", "collection", "external_type", "match_type", "eai:appName"]))

    w("\n## Field aliases\n\n")
    w(table(sp.rest("/servicesNS/-/-/data/props/fieldaliases"), ["title", "value", "eai:appName"]))

    w("\n## Calculated fields\n\n")
    w(table(sp.rest("/servicesNS/-/-/data/props/calcfields"), ["title", "value", "eai:appName"]))

    w("\n## Data models\n\n")
    w(table(sp.rest("/servicesNS/-/-/datamodel/model"), ["title", "eai:appName", "acceleration"]))

    w("\n## Scheduled searches\n\n")
    sched = [s for s in sp.rest("/services/saved/searches") if s.get("is_scheduled")]
    w(table(sched, ["title", "cron_schedule", "dispatch.earliest_time", "dispatch.latest_time",
                    "eai:acl.app", "eai:acl.owner"]))

    w("\n## Schedule distribution by minute\n\n")
    w(table(sp.search(
        "| rest /services/saved/searches | search is_scheduled=1 "
        "| rex field=cron_schedule \"^(?<minute>\\S+)\" | stats count BY minute | sort - count"),
        ["minute", "count"]))

    w("\n## Roles\n\n")
    w(table(sp.rest("/services/authorization/roles"),
            ["title", "srchIndexesAllowed", "srchIndexesDefault", "srchTimeWin", "srchJobsQuota"]))

    w("\n---\n\nRemaining manual steps (see COLLECT.md): per-sourcetype field coverage, "
      "format variations, CIM population checks, known issues.\n")


if __name__ == "__main__":
    main()
