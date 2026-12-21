#!/usr/bin/env python3
"""
username-sweep -- broad username -> accounts enumeration.

Sherlock/Maigret-style, but self-contained: drives the WhatsMyName dataset
(~690 sites, community-maintained detection rules) over plain threaded HTTP.
No external binary, no API key, no browser.

    poetry run python username-sweep/username_sweep.py bella.tmz
    poetry run python username-sweep/username_sweep.py bella.tmz --found-only
    poetry run python username-sweep/username_sweep.py bella.tmz --cat social,dating
    poetry run python username-sweep/username_sweep.py bella.tmz --out investigations/bella.csv
    poetry run python username-sweep/username_sweep.py --selftest     # offline

Detection is the dataset's own: a site says "exists" only when the HTTP code
matches e_code AND the e_string marker is in the body AND the m_string
(missing marker) is not. Everything else is 'unknown' (bot-block / JS shell /
timeout), never silently treated as absent.

A hit is a LEAD, not a link. Handles collide. Confirm a hit with a second
independent tie (same face / bio / email) before folding it into a case file --
the same rule the rest of the suite's /investigate flow uses.
"""
import argparse
import csv
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed

DATA = os.path.join(os.path.dirname(__file__), "data", "wmn-data.json")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "\
     "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"

try:
    import requests
except ImportError:
    requests = None


def load_sites(path=DATA):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["sites"]


def check(site, username, timeout):
    """Return (verdict, url) where verdict in exists|absent|unknown."""
    url = site["uri_check"].format(account=username)
    try:
        r = requests.get(
            url,
            headers={"User-Agent": UA, "Accept": "*/*"},
            timeout=timeout,
            allow_redirects=True,
        )
    except Exception:
        return "unknown", url
    body = r.text or ""
    e_code = site.get("e_code")
    e_str = site.get("e_string")
    m_code = site.get("m_code")
    m_str = site.get("m_string")

    code_ok = (e_code is None) or (r.status_code == e_code)
    estr_ok = (e_str is None) or (e_str in body)
    mstr_hit = bool(m_str) and (m_str in body)
    mcode_hit = (m_code is not None) and (r.status_code == m_code)

    if code_ok and estr_ok and not mstr_hit:
        return "exists", url
    if mstr_hit or mcode_hit:
        return "absent", url
    return "unknown", url


def valid_for_site(site, username):
    """Honour the dataset's username rules so we don't ping sites that would
    reject the handle's charset outright (dots, length, etc.)."""
    import re
    rule = site.get("strip_bad_char")
    if rule:
        for ch in rule:
            username = username.replace(ch, "")
    rx = site.get("valid_username_rules") or site.get("regexCheck")
    if rx:
        try:
            if not re.fullmatch(rx, username):
                return None
        except re.error:
            pass
    return username or None


def run(username, threads, timeout, cats, only, found_only):
    sites = load_sites()
    if cats:
        cats = {c.strip().lower() for c in cats.split(",")}
        sites = [s for s in sites if str(s.get("cat", "")).lower() in cats]
    if only:
        want = {c.strip().lower() for c in only.split(",")}
        sites = [s for s in sites if s["name"].lower() in want]

    rows, lock = [], threading.Lock()

    def work(site):
        uname = valid_for_site(site, username)
        if uname is None:
            return (site["name"], "skip", site.get("uri_check", ""))
        v, url = check(site, uname, timeout)
        return (site["name"], v, url)

    with ThreadPoolExecutor(max_workers=threads) as ex:
        futs = [ex.submit(work, s) for s in sites]
        for f in as_completed(futs):
            with lock:
                rows.append(f.result())

    order = {"exists": 0, "unknown": 1, "absent": 2, "skip": 3}
    rows.sort(key=lambda r: (order[r[1]], r[0].lower()))

    ne = sum(r[1] == "exists" for r in rows)
    print(f"{'SITE':22} {'VERDICT':8} URL")
    for name, v, url in rows:
        if found_only and v != "exists":
            continue
        print(f"{name:22} {v:8} {url}")
    na = sum(r[1] == "absent" for r in rows)
    nu = sum(r[1] == "unknown" for r in rows)
    ns = sum(r[1] == "skip" for r in rows)
    print(f"\n{ne} exist, {na} absent, {nu} unknown, {ns} skipped "
          f"(handle invalid for site). "
          f"'exists' = a LEAD to eyeball, not a confirmed link.")
    return rows


def selftest():
    sites = load_sites()
    assert len(sites) > 100, "dataset too small"
    sample = next(s for s in sites if "uri_check" in s)
    assert "{account}" in sample["uri_check"]
    print(f"OK: {len(sites)} sites loaded, schema sane.")


def main():
    ap = argparse.ArgumentParser(description="Broad username -> accounts sweep (WhatsMyName-backed).")
    ap.add_argument("handle", nargs="?")
    ap.add_argument("--threads", type=int, default=30)
    ap.add_argument("--timeout", type=float, default=8.0)
    ap.add_argument("--cat", help="comma-separated category filter (e.g. social,dating,adult)")
    ap.add_argument("--only", help="comma-separated site-name subset")
    ap.add_argument("--found-only", action="store_true")
    ap.add_argument("--out", help="write found accounts to this CSV")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()

    if a.selftest:
        selftest()
        return
    if not a.handle:
        ap.error("handle required (or --selftest)")
    if requests is None:
        sys.exit("requests not installed; run inside the suite's poetry env.")

    rows = run(a.handle, a.threads, a.timeout, a.cat, a.only, a.found_only)

    if a.out:
        found = [r for r in rows if r[1] == "exists"]
        with open(a.out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["site", "verdict", "url"])
            w.writerows(found)
        print(f"wrote {len(found)} found accounts -> {a.out}")


if __name__ == "__main__":
    main()
