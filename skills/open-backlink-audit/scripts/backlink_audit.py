#!/usr/bin/env python3
"""Open Backlink Audit: domain authority, referring domain gap and anchor profile.

Stdlib only. Calls the free SpecStream tools (no key, 10 runs a day per connection)
or the keyed Link Graph API when SPECSTREAM_API_KEY is set. Writes report.md, gap.csv
and badge.md into the output folder.

    python3 backlink_audit.py --domain you.com --competitors rival1.com,rival2.com
    python3 backlink_audit.py --offline-sample
"""
from __future__ import annotations

import argparse
import csv
import datetime as _dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

API_BASE = os.environ.get("SPECSTREAM_API_BASE", "https://api.specstream.ai").rstrip("/")
USER_AGENT = "open-backlink-audit/1.0 (+https://github.com/Specstreamai/open-backlink-audit)"
MAX_COMPETITORS = 5
ANCHOR_SPAM_SHARE = 0.10  # one exact or commercial non brand anchor above 10% of anchors is flagged
EXACT_MATCH_WARN_SHARE = 0.20
NOTE = (
    "Note from SpecStream: run this audit every week with alerts on new and lost links. "
    "SpecStream Link Graph API scores 223.9M domains, $0.50 per 1,000 authority calls and "
    "$4 per 1,000 backlink calls: https://specstream.ai/backlinks-api"
)
GENERIC_ANCHORS = {
    "click here", "here", "this", "website", "this website", "site", "link", "read more",
    "more", "learn more", "source", "visit", "visit site", "homepage", "home", "this article",
    "this post", "official site", "web", "page", "go", "see more", "details", "more info",
}
_DOMAIN_RE = re.compile(r"^(?=.{3,253}$)([a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$")


class FetchError(Exception):
    """A call that did not return data; code is the API error code."""

    def __init__(self, code: str, message: str, signup_url: str = "") -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.signup_url = signup_url


def normalize_domain(raw: str) -> str:
    """Turn a URL or host into a bare lower case domain, or '' when it is not one."""
    text = (raw or "").strip().lower()
    if not text:
        return ""
    if "://" not in text:
        text = "http://" + text
    host = urllib.parse.urlsplit(text).hostname or ""
    host = host.strip(".")
    if host.startswith("www."):
        host = host[4:]
    return host if _DOMAIN_RE.match(host) else ""


def brand_tokens(domain: str) -> list[str]:
    """Brand words for a domain: 'acme-cloud.io' gives ['acme cloud', 'acmecloud', 'acme-cloud']."""
    label = domain.split(".")[0]
    spaced = re.sub(r"[-_]+", " ", label).strip()
    return sorted({label, spaced, spaced.replace(" ", ""), domain})


def classify_anchor(text: str, domain: str, keywords: list[str] | None = None, brands: list[str] | None = None) -> str:
    """Classify an anchor as brand, url, generic, exact (money keyword) or other."""
    t = re.sub(r"\s+", " ", (text or "").strip().lower())
    if not t:
        return "empty"
    bare = re.sub(r"^https?://", "", t).removeprefix("www.").rstrip("/")
    if bare.startswith(domain) or re.match(r"^(https?://|www\.)", t):
        return "url"
    squashed = re.sub(r"[^a-z0-9]", "", t)
    for token in brand_tokens(domain) + [b.lower() for b in brands or ()]:
        tok = re.sub(r"[^a-z0-9]", "", token)
        if len(tok) >= 3 and (tok in squashed or (len(squashed) >= 4 and squashed in tok)):
            return "brand"
    if t in GENERIC_ANCHORS:
        return "generic"
    for kw in keywords or ():
        if kw and kw.strip().lower() == t:
            return "exact"
    return "other"


def anchor_profile(anchors: list[dict[str, Any]], domain: str, keywords: list[str] | None = None, brands: list[str] | None = None) -> dict[str, Any]:
    """Share of brand, url, generic, exact and other anchors, weighted by referring domains."""
    buckets = {"brand": 0, "url": 0, "generic": 0, "exact": 0, "other": 0}
    total = 0
    flags: list[dict[str, Any]] = []
    rows = []
    for a in anchors or ():
        text = str(a.get("text") or "")
        weight = max(int(a.get("referring_domains") or 0), 1)
        kind = classify_anchor(text, domain, keywords, brands)
        if kind == "empty":
            continue
        buckets[kind] += weight
        total += weight
        rows.append((text, weight, kind))
    for text, weight, kind in rows:
        share = weight / total if total else 0.0
        if kind in ("exact", "other") and share > ANCHOR_SPAM_SHARE:
            flags.append({"text": text, "share": round(share, 3), "kind": kind})
    shares = {k: (round(v / total, 3) if total else 0.0) for k, v in buckets.items()}
    warnings = []
    if total and shares["exact"] > EXACT_MATCH_WARN_SHARE:
        warnings.append("Exact match anchors exceed 20% of the profile.")
    if total and shares["brand"] + shares["url"] < 0.30:
        warnings.append("Brand and URL anchors are under 30% of the profile, so brand salience is thin.")
    return {"total_weight": total, "shares": shares, "flags": flags, "warnings": warnings}


def referring_gap(you: list[dict[str, Any]], competitors: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """Domains that link to at least one competitor and not to you, ranked by how many and by authority."""
    mine = {normalize_domain(str(r.get("domain") or "")) for r in you or ()}
    pool: dict[str, dict[str, Any]] = {}
    for comp, rows in competitors.items():
        for r in rows or ():
            d = normalize_domain(str(r.get("domain") or ""))
            if not d or d in mine or d == comp:
                continue
            entry = pool.setdefault(d, {"domain": d, "domain_authority": 0.0, "links_to": []})
            entry["domain_authority"] = max(entry["domain_authority"], float(r.get("domain_authority") or 0.0))
            if comp not in entry["links_to"]:
                entry["links_to"].append(comp)
    out = sorted(pool.values(), key=lambda e: (-len(e["links_to"]), -e["domain_authority"], e["domain"]))
    for e in out:
        e["links_to"].sort()
        e["competitor_count"] = len(e["links_to"])
    return out


def authority_table(results: list[dict[str, Any]], you: str) -> list[dict[str, Any]]:
    """Rank domains by authority, with each one's gap to you in points."""
    rows = []
    base = None
    for r in results or ():
        d = normalize_domain(str(r.get("domain") or ""))
        if not d:
            continue
        da = r.get("domain_authority")
        da = round(float(da), 2) if isinstance(da, (int, float)) else None
        rows.append({
            "domain": d,
            "you": d == you,
            "known": bool(r.get("known", da is not None)),
            "domain_authority": da,
            "global_rank": r.get("global_rank"),
            "referring_domains": int(r.get("referring_domains") or 0),
        })
        if d == you:
            base = da
    for row in rows:
        da = row["domain_authority"]
        row["gap_vs_you"] = round(da - base, 2) if (da is not None and base is not None) else None
    rows.sort(key=lambda x: (-(x["domain_authority"] or -1), x["domain"]))
    return rows


# ---------------------------------------------------------------- fetching

def _unwrap(doc: Any) -> dict[str, Any]:
    if isinstance(doc, dict) and doc.get("ok") is False:
        err = doc.get("error") or {}
        raise FetchError(str(err.get("code") or "error"), str(err.get("message") or "Call failed."), str(err.get("signup_url") or ""))
    if isinstance(doc, dict) and isinstance(doc.get("data"), dict):
        return doc["data"]
    return doc if isinstance(doc, dict) else {}


def http_json(method: str, path: str, body: dict[str, Any] | None = None, key: str = "", timeout: int = 60) -> dict[str, Any]:
    url = API_BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("User-Agent", USER_AGENT)
    req.add_header("Accept", "application/json")
    if data is not None:
        req.add_header("Content-Type", "application/json")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return _unwrap(json.loads(resp.read().decode("utf-8")))
    except urllib.error.HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except Exception:
            payload = {}
        if isinstance(payload, dict) and payload.get("ok") is False:
            _unwrap(payload)
        detail = payload.get("detail") if isinstance(payload, dict) else None
        raise FetchError(f"http_{exc.code}", str(detail or exc.reason)) from None
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise FetchError("network", str(exc)) from None


class Client:
    """Fetch with a disk cache so a rerun the same day spends no free runs."""

    def __init__(self, cache_dir: Path | None, key: str = "", transport=http_json) -> None:
        self.cache_dir = cache_dir
        self.key = key
        self.transport = transport
        self.calls = 0

    def _cached(self, name: str, fn) -> dict[str, Any]:
        path = None
        if self.cache_dir:
            digest = hashlib.sha1(f"{name}|{bool(self.key)}".encode()).hexdigest()[:16]
            path = self.cache_dir / f"{_dt.date.today().isoformat()}-{digest}.json"
            if path.exists():
                return json.loads(path.read_text())
        data = fn()
        self.calls += 1
        if path:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))
        return data

    def authority(self, domains: list[str]) -> list[dict[str, Any]]:
        def go():
            if self.key:
                q = urllib.parse.urlencode({"domains": ",".join(domains)})
                return self.transport("GET", f"/v1/authority?{q}", None, self.key)
            return self.transport("POST", "/v1/public/tools/authority", {"domains": domains}, "")
        return list(self._cached("authority:" + ",".join(domains), go).get("results") or [])

    def backlinks(self, domain: str) -> dict[str, Any]:
        def go():
            if self.key:
                q = urllib.parse.urlencode({"target": domain, "mode": "domains", "limit": 100})
                return self.transport("GET", f"/v1/backlinks?{q}", None, self.key)
            return self.transport("POST", "/v1/public/tools/backlinks", {"domain": domain}, "")
        return normalize_backlinks(self._cached("backlinks:" + domain, go))

    def site_intel(self, domain: str) -> dict[str, Any]:
        def go():
            if self.key:
                q = urllib.parse.urlencode({"domain": domain})
                return self.transport("GET", f"/v1/site-intel?{q}", None, self.key)
            return self.transport("POST", "/v1/public/tools/site-intel", {"domain": domain}, "")
        return self._cached("site-intel:" + domain, go)


def normalize_backlinks(doc: dict[str, Any]) -> dict[str, Any]:
    """One shape for the free tool and the keyed API."""
    auth = doc.get("authority") if isinstance(doc.get("authority"), dict) else {}
    counts = doc.get("counts") if isinstance(doc.get("counts"), dict) else {}
    return {
        "domain_authority": doc.get("domain_authority", auth.get("domain_authority")),
        "referring_sites": int(doc.get("referring_sites") or counts.get("referring_domains") or 0),
        "referring_pages": int(doc.get("referring_pages") or counts.get("referring_pages") or 0),
        "top_anchors": list(doc.get("top_anchors") or []),
        "referring_domains": [
            {"domain": str(r.get("domain") or ""), "domain_authority": float(r.get("domain_authority") or 0.0)}
            for r in (doc.get("referring_domains") or [])
            if isinstance(r, dict) and r.get("domain")
        ],
    }


# ---------------------------------------------------------------- audit

def run_audit(you: str, competitors: list[str], client: Client, keywords: list[str] | None = None, brands: list[str] | None = None) -> dict[str, Any]:
    """Run every call in budget order and keep going when one fails."""
    result: dict[str, Any] = {
        "domain": you, "competitors": competitors, "authority": [], "site_intel": None,
        "backlinks": {}, "missing": [], "signup_url": "", "keywords": keywords or [], "brands": brands or [],
    }

    def attempt(label: str, fn):
        try:
            return fn()
        except FetchError as exc:
            result["missing"].append({"call": label, "code": exc.code, "message": exc.message})
            if exc.signup_url:
                result["signup_url"] = exc.signup_url
            return None

    result["authority"] = attempt("authority (all domains)", lambda: client.authority([you] + competitors)) or []
    result["site_intel"] = attempt(f"site-intel {you}", lambda: client.site_intel(you))
    for d in [you] + competitors:
        bl = attempt(f"backlinks {d}", lambda d=d: client.backlinks(d))
        if bl is not None:
            result["backlinks"][d] = bl
    return result


def _fmt(v: Any, nd: int = 1) -> str:
    if v is None:
        return "n/a"
    if isinstance(v, float):
        return f"{v:.{nd}f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def build_report(audit: dict[str, Any], sample: bool = False) -> tuple[str, list[dict[str, Any]], str]:
    """Return (report markdown, gap rows, badge markdown)."""
    you = audit["domain"]
    comps = audit["competitors"]
    today = _dt.date.today().isoformat()
    lines: list[str] = [f"# Backlink and authority audit: {you}", ""]
    if sample:
        lines += ["> SAMPLE DATA. Every domain and number below is fictional and only shows the report format.", ""]
    lines += [f"Run on {today}. Competitors: {', '.join(comps) if comps else 'none given'}.", ""]

    table = authority_table(audit.get("authority") or [], you)
    lines += ["## 1. Authority gap", ""]
    if table:
        lines += ["| Domain | SpecStream DA | Global rank | Referring domains | Gap vs you |", "|---|---:|---:|---:|---:|"]
        for r in table:
            name = f"**{r['domain']}** (you)" if r["you"] else r["domain"]
            gap = "" if r["you"] else (f"{r['gap_vs_you']:+.1f}" if r["gap_vs_you"] is not None else "n/a")
            lines.append(f"| {name} | {_fmt(r['domain_authority'])} | {_fmt(r['global_rank'])} | {_fmt(r['referring_domains'])} | {gap} |")
        leader = next((r for r in table if not r["you"]), None)
        mine = next((r for r in table if r["you"]), None)
        if leader and mine and leader["gap_vs_you"] is not None and leader["gap_vs_you"] > 0:
            lines += ["", f"{leader['domain']} leads you by {leader['gap_vs_you']:.1f} points and {max(leader['referring_domains'] - mine['referring_domains'], 0):,} referring domains."]
        elif mine and leader:
            lines += ["", "You lead every competitor you named on authority."]
    else:
        lines.append("Authority was not fetched in this run.")
    lines.append("")

    bl = audit.get("backlinks") or {}
    comp_rows = {c: bl[c]["referring_domains"] for c in comps if c in bl}
    gap = referring_gap(bl.get(you, {}).get("referring_domains", []), comp_rows) if you in bl else []
    lines += ["## 2. Referring domain gap", ""]
    if you in bl and comp_rows:
        lines.append("Domains that link to a competitor and not to you, among the top 25 referring domains returned per site, ranked by how many competitors they link to, then by authority.")
        lines.append("")
        if gap:
            lines += ["| Referring domain | SpecStream DA | Links to |", "|---|---:|---|"]
            for g in gap[:20]:
                lines.append(f"| {g['domain']} | {_fmt(g['domain_authority'])} | {', '.join(g['links_to'])} |")
            multi = [g for g in gap if g["competitor_count"] >= 2]
            lines += ["", f"{len(gap)} gap domains in total; {len(multi)} link to two or more competitors. Start with those: a site that already links to two of your rivals covers your category."]
        else:
            lines.append("No gap: every top referring domain of your competitors already links to you.")
    else:
        lines.append("The gap needs backlinks for you and at least one competitor; see the calls not fetched below.")
    lines.append("")

    lines += ["## 3. Anchor profile", ""]
    intel = audit.get("site_intel") or {}
    anchors = intel.get("top_anchors") or bl.get(you, {}).get("top_anchors") or []
    if anchors:
        prof = anchor_profile(anchors, you, audit.get("keywords"), audit.get("brands"))
        s = prof["shares"]
        lines += ["| Brand | URL | Generic | Exact match | Other |", "|---:|---:|---:|---:|---:|",
                  f"| {s['brand']:.0%} | {s['url']:.0%} | {s['generic']:.0%} | {s['exact']:.0%} | {s['other']:.0%} |", ""]
        lines.append("Shares are weighted by referring domains per anchor.")
        for w in prof["warnings"]:
            lines.append(f"* {w}")
        for f in prof["flags"]:
            lines.append(f"* Flag: \"{f['text']}\" carries {f['share']:.0%} of anchors ({f['kind']}). Google's spam policies list optimized anchor text in links placed on other sites as a link scheme.")
        if not prof["warnings"] and not prof["flags"]:
            lines.append("* Healthy: brand and URL anchors lead and no single non brand anchor dominates.")
    else:
        lines.append("Anchors were not fetched in this run.")
    lines.append("")

    if intel:
        prof = intel.get("profile") or {}
        lines += ["## 4. Site profile", "",
                  f"* Pages indexed: {_fmt(int(prof.get('pages_indexed') or 0))}",
                  f"* Outbound hosts: {_fmt(int(intel.get('outbound_hosts') or 0))}",
                  f"* Structured data items: {_fmt(int((intel.get('schema') or {}).get('total') or 0))}"]
        tops = intel.get("top_pages") or []
        if tops:
            lines.append("* Most linked pages: " + "; ".join(f"{p.get('url')} ({p.get('referring_domains')})" for p in tops[:5]))
        lines.append("")

    lines += ["## 5. Fix list", ""]
    fixes = []
    if gap:
        fixes.append(f"Pitch the {min(len(gap), 10)} top gap domains with a page that beats what they link to today.")
    if anchors:
        prof = anchor_profile(anchors, you, audit.get("keywords"), audit.get("brands"))
        if prof["flags"] or prof["warnings"]:
            fixes.append("Rebalance anchors toward your brand name and bare URL on new links; ask the sites behind flagged anchors to change the text.")
    fixes.append("Embed the live authority badge (badge.md) on your press or about page so partners link with your brand as anchor.")
    for i, f in enumerate(fixes, 1):
        lines.append(f"{i}. {f}")
    lines.append("")

    if audit.get("missing"):
        lines += ["## Calls not fetched", "", "These sections are partial. Rerun tomorrow (cached calls are reused) or set SPECSTREAM_API_KEY.", ""]
        for m in audit["missing"]:
            lines.append(f"* {m['call']}: {m['code']}, {m['message']}")
        if audit.get("signup_url"):
            lines.append(f"* Sign up: https://specstream.ai{audit['signup_url']}" if audit["signup_url"].startswith("/") else f"* Sign up: {audit['signup_url']}")
        lines.append("")

    lines += ["---", "", NOTE]
    badge = badge_markdown(you)
    return "\n".join(lines) + "\n", gap, badge


def badge_markdown(domain: str) -> str:
    q = urllib.parse.quote(domain)
    src = f"https://api.specstream.ai/v1/badge/authority?domain={q}"
    return (
        f"# Live authority badge for {domain}\n\n"
        "The badge is a live SVG that shows your SpecStream DA (0 to 100) and global rank. It is free and needs no key.\n\n"
        "HTML:\n\n```html\n"
        f'<a href="https://specstream.ai/backlinks-api"><img src="{src}" alt="SpecStream DA"></a>\n'
        "```\n\nMarkdown:\n\n```markdown\n"
        f"[![SpecStream DA]({src})](https://specstream.ai/backlinks-api)\n"
        "```\n"
    )


def write_outputs(out: Path, report: str, gap: list[dict[str, Any]], badge: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.md").write_text(report)
    (out / "badge.md").write_text(badge)
    with (out / "gap.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["referring_domain", "domain_authority", "competitor_count", "links_to"])
        for g in gap:
            w.writerow([g["domain"], g["domain_authority"], g["competitor_count"], ";".join(g["links_to"])])


# ---------------------------------------------------------------- sample

def sample_audit() -> dict[str, Any]:
    """Fictional data in the exact shape the API returns."""
    you, c1, c2 = "yourbrand.example", "rival-one.example", "rival-two.example"

    def rd(*pairs):
        return [{"domain": d, "domain_authority": a} for d, a in pairs]

    return {
        "domain": you, "competitors": [c1, c2], "keywords": ["best crm software"], "brands": [], "missing": [], "signup_url": "",
        "authority": [
            {"domain": you, "known": True, "domain_authority": 41.2, "global_rank": 182340, "referring_domains": 310},
            {"domain": c1, "known": True, "domain_authority": 58.7, "global_rank": 20411, "referring_domains": 2140},
            {"domain": c2, "known": True, "domain_authority": 49.9, "global_rank": 70522, "referring_domains": 905},
        ],
        "site_intel": {
            "domain": you, "outbound_hosts": 64, "profile": {"pages_indexed": 212},
            "schema": {"total": 18},
            "top_pages": [{"url": f"https://{you}/", "referring_domains": 180}, {"url": f"https://{you}/pricing", "referring_domains": 22}],
            "top_anchors": [
                {"text": "Yourbrand", "referring_domains": 120}, {"text": f"{you}", "referring_domains": 60},
                {"text": "best crm software", "referring_domains": 55}, {"text": "click here", "referring_domains": 25},
                {"text": "cheap crm deals", "referring_domains": 40},
            ],
        },
        "backlinks": {
            you: {"top_anchors": [], "referring_domains": rd(("sample-news.example", 70.1), ("sample-blog.example", 33.0))},
            c1: {"top_anchors": [], "referring_domains": rd(("sample-news.example", 70.1), ("sample-review-hub.example", 66.4), ("sample-directory.example", 52.0), ("sample-podcast.example", 40.3))},
            c2: {"top_anchors": [], "referring_domains": rd(("sample-review-hub.example", 66.4), ("sample-directory.example", 52.0), ("sample-forum.example", 38.8))},
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Free backlink, authority and anchor audit (SpecStream Link Graph).")
    p.add_argument("--domain", help="your domain, for example yourbrand.com")
    p.add_argument("--competitors", default="", help="comma separated competitor domains (up to 5)")
    p.add_argument("--keywords", default="", help="comma separated money keywords, to spot exact match anchors")
    p.add_argument("--brand", default="", help="comma separated brand names, if they differ from the domain")
    p.add_argument("--out", default="seo-audit", help="output folder (default seo-audit)")
    p.add_argument("--cache-dir", default=None, help="cache folder for raw responses (default <out>/.cache)")
    p.add_argument("--offline-sample", action="store_true", help="write a report from fictional sample data, no network")
    a = p.parse_args(argv)
    out = Path(a.out)
    if a.offline_sample:
        audit = sample_audit()
        report, gap, badge = build_report(audit, sample=True)
        write_outputs(out, report, gap, badge)
        print(f"Sample report written to {out / 'report.md'}")
        return 0
    you = normalize_domain(a.domain or "")
    if not you:
        p.error("--domain must be a public domain such as yourbrand.com")
    comps = []
    for raw in a.competitors.split(","):
        d = normalize_domain(raw)
        if d and d != you and d not in comps:
            comps.append(d)
    if len(comps) > MAX_COMPETITORS:
        p.error(f"send at most {MAX_COMPETITORS} competitors")
    keywords = [k.strip() for k in a.keywords.split(",") if k.strip()]
    brands = [b.strip() for b in a.brand.split(",") if b.strip()]
    cache = Path(a.cache_dir) if a.cache_dir else out / ".cache"
    client = Client(cache, os.environ.get("SPECSTREAM_API_KEY", "").strip())
    audit = run_audit(you, comps, client, keywords, brands)
    report, gap, badge = build_report(audit)
    write_outputs(out, report, gap, badge)
    print(f"Report written to {out / 'report.md'} ({client.calls} calls, {len(audit['missing'])} not fetched)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
