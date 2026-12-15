#!/usr/bin/env python3
"""Deterministic helpers for the dev-digest skill (stdlib only).

Subcommands
  window  Compute the lookback window from state.json and/or overrides.
  rank    Dedupe, filter, score and cap candidate items; write the bibliography JSON.
  commit  Record the published items in state.json and prune old entries.

Run with an interpreter, for example:
  python3 scripts/digest_items.py window --state digests/state.json
  python3 scripts/digest_items.py rank --state digests/state.json \
      --candidates .scratch/dev-digest/candidates.json \
      --since 2026-11-12T07:00:00Z --until 2026-11-19T07:00:00Z \
      --out digests/2026-11-19.bib.json
  python3 scripts/digest_items.py commit --state digests/state.json \
      --bib digests/2026-11-19.bib.json

See references/schemas.md for every JSON shape used here.
"""

import argparse
import json
import math
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

STATE_VERSION = 1

# Query parameters that never change what a URL points to.
TRACKING_PARAMS = {
    "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "ref_src", "ref_url",
    "s", "si", "t", "source", "share", "igshid", "feature", "trk", "trackingid",
}

# Engagement level that earns the full 2 points, per platform (log-scaled below it).
ENGAGEMENT_REFERENCE = {
    "reddit": 500, "hn": 300, "x": 1000, "bluesky": 300, "mastodon": 200,
    "youtube": 500, "linkedin": 300, "github": 1000, "lobsters": 60,
    "academic": 250, "default": 300,
}


# ---------------------------------------------------------------- helpers

def now_utc():
    return datetime.now(timezone.utc).replace(microsecond=0)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_dt(value):
    """Parse ISO date/datetime, YYYY-MM, or YYYY. Returns (datetime, precision)."""
    if value is None or value == "":
        return None, None
    s = str(value).strip()
    if re.fullmatch(r"\d{4}", s):
        return datetime(int(s), 1, 1, tzinfo=timezone.utc), "year"
    if re.fullmatch(r"\d{4}-\d{2}", s):
        y, m = s.split("-")
        return datetime(int(y), int(m), 1, tzinfo=timezone.utc), "month"
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None, None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt, ("day" if len(s) <= 10 else "time")


def load_json(path, default=None):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    return default


def write_json(path, data):
    """Atomic write so an interrupted run never leaves a half-written file."""
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    os.chmod(tmp, 0o644)  # mkstemp creates 0600; outputs are ordinary shared files
    os.replace(tmp, path)


def load_state(path):
    state = load_json(path, None) or {}
    state.setdefault("version", STATE_VERSION)
    state.setdefault("last_run", None)
    state.setdefault("reported", {})
    return state


# ------------------------------------------------------- identity / dedupe

ARXIV_RE = re.compile(r"(\d{4}\.\d{4,5})(v\d+)?", re.I)


def norm_doi(doi):
    if not doi:
        return None
    d = str(doi).strip().lower()
    d = re.sub(r"^(https?://)?(dx\.)?doi\.org/", "", d)
    d = re.sub(r"^doi:\s*", "", d)
    return d or None


def arxiv_id(url, doi):
    d = norm_doi(doi) or ""
    source = d[len("10.48550/arxiv."):] if d.startswith("10.48550/arxiv.") else None
    if source is None and url and "arxiv.org/" in url.lower():
        source = url
    m = ARXIV_RE.search(source) if source else None
    return m.group(1) if m else None


def norm_url(url):
    if not url:
        return None
    try:
        parts = urlsplit(str(url).strip())
    except ValueError:
        return None
    if not parts.netloc:
        return None
    host = parts.netloc.lower()
    host = re.sub(r"^(www\.|m\.|mobile\.|old\.|np\.)", "", host)
    if host == "twitter.com":
        host = "x.com"
    path = parts.path or "/"
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True)
             if not k.lower().startswith("utm_") and k.lower() not in TRACKING_PARAMS]
    if host == "youtu.be":
        query = [("v", path.strip("/"))]
        host, path = "youtube.com", "/watch"
    if host == "youtube.com" and path == "/watch":
        query = [(k, v) for k, v in query if k == "v"]
    if host == "news.ycombinator.com":
        query = [(k, v) for k, v in query if k == "id"]
    path = re.sub(r"/+$", "", path) or "/"
    return urlunsplit(("https", host, path, urlencode(sorted(query)), ""))


def canonical_url(url, doi=None):
    """Display URL: arXiv abs page without version; otherwise the URL as given."""
    aid = arxiv_id(url, doi)
    if aid:
        return "https://arxiv.org/abs/" + aid
    return url


def host_of(url):
    nu = norm_url(url)
    return urlsplit(nu).netloc if nu else None


def title_key(title):
    if not title:
        return None
    t = re.sub(r"[^a-z0-9 ]+", " ", str(title).lower())
    t = re.sub(r"\s+", " ", t).strip()
    return ("title:" + t) if len(t) >= 20 else None


def identity_keys(item):
    keys = []
    aid = arxiv_id(item.get("url"), item.get("doi"))
    if aid:
        keys.append("arxiv:" + aid)
    doi = norm_doi(item.get("doi"))
    if doi:
        keys.append("doi:" + doi)
    for u in [item.get("url")] + [a.get("url") for a in item.get("also_on", [])]:
        nu = norm_url(u)
        if nu:
            keys.append("url:" + nu)
    tk = title_key(item.get("title"))
    if tk:
        keys.append(tk)
    return list(dict.fromkeys(keys))


# ------------------------------------------------------------------ scoring

def recency_points(dt, precision, start, end):
    if dt is None:
        return 0.5
    if precision == "year":
        return 0.5 if dt.year >= start.year else None
    if precision == "month":
        return 1.0 if (dt.year, dt.month) >= (start.year, start.month) else None
    if dt < start - timedelta(hours=12):  # small grace for timezone fuzz
        return None
    span = max((end - start).total_seconds(), 1.0)
    frac = min(max((dt - start).total_seconds() / span, 0.0), 1.0)
    return round(2.0 * frac, 2)


def engagement_points(item):
    e = item.get("engagement") or {}
    platform = (item.get("platform") or "").lower()
    if item.get("type") == "academic":
        cites = e.get("citations", item.get("citation_count"))
        if cites is None:
            return 0.5
        raw, ref = float(cites) * 5, ENGAGEMENT_REFERENCE["academic"]
    else:
        nums = {k: float(e[k]) for k in ("score", "upvotes", "likes", "stars",
                                          "comments", "reposts", "views") if e.get(k) is not None}
        if not nums:
            return 0.5  # blogs, news and release notes rarely expose numbers
        raw = (nums.get("score", 0) + nums.get("upvotes", 0) + nums.get("likes", 0)
               + nums.get("stars", 0) + 2 * nums.get("comments", 0)
               + 2 * nums.get("reposts", 0) + nums.get("views", 0) / 100)
        ref = ENGAGEMENT_REFERENCE.get(platform, ENGAGEMENT_REFERENCE["default"])
    return round(min(2.0, 2.0 * math.log1p(raw) / math.log1p(ref)), 2)


def authority_points(item):
    if item.get("primary"):
        return 2.0
    if item.get("type") == "academic":
        return 1.5 if norm_doi(item.get("doi")) and not arxiv_id(item.get("url"), item.get("doi")) else 1.0
    return 0.5


def bonus_points(item):
    home = host_of(item.get("url"))
    other_hosts = {host_of(a.get("url")) for a in item.get("also_on", [])} - {home, None}
    b = 0.5 * len(other_hosts)
    if item.get("context_note"):
        b += 1.0
    return min(1.0, b)


def score(item, start, end):
    tm = item.get("topic_match")
    try:
        tm = float(tm)
    except (TypeError, ValueError):
        tm = 1.0
    tm = max(0.0, min(3.0, tm))
    if tm == 0:
        return None, "off_topic"
    dt, precision = parse_dt(item.get("date") or item.get("year"))
    rec = recency_points(dt, precision, start, end)
    if rec is None:
        return None, "out_of_window"
    parts = {
        "topic": tm,
        "recency": rec,
        "engagement": engagement_points(item),
        "authority": authority_points(item),
        "bonus": bonus_points(item),
    }
    return parts, None


# --------------------------------------------------------------- commands

def cmd_window(args):
    state = load_state(args.state)
    end = now_utc()
    if args.window:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)([hd])", args.window.strip().lower())
        if not m:
            sys.exit("--window must look like 36h or 2d")
        hours = float(m.group(1)) * (24 if m.group(2) == "d" else 1)
        start, basis = end - timedelta(hours=hours), "window"
    elif args.days:
        start, basis = end - timedelta(days=args.days), "days"
    elif state.get("last_run"):
        start, basis = parse_dt(state["last_run"])[0], "last_run"
    else:
        start, basis = end - timedelta(days=args.default_days), "default"
    capped = False
    if (end - start) > timedelta(days=args.max_days):
        start, capped = end - timedelta(days=args.max_days), True
    days = max(1, math.ceil((end - start).total_seconds() / 86400))
    json.dump({"start": iso(start), "end": iso(end), "days": days,
               "basis": basis, "capped": capped}, sys.stdout, indent=2)
    sys.stdout.write("\n")


def merge_into(keep, other):
    seen = {norm_url(keep.get("url"))} | {norm_url(a.get("url")) for a in keep.get("also_on", [])}
    for cand in [other] + other.get("also_on", []):
        nu = norm_url(cand.get("url"))
        if nu and nu not in seen:
            keep.setdefault("also_on", []).append(
                {"platform": cand.get("platform"), "url": cand.get("url")})
            seen.add(nu)
    for field in ("doi", "authors", "context_note", "citation_count", "engagement", "journal"):
        if not keep.get(field) and other.get(field):
            keep[field] = other[field]
    # Prefer an https URL over plain http for the item's main link.
    ku, ou = keep.get("url") or "", other.get("url") or ""
    if ku.startswith("http://") and ou.startswith("https://") and norm_url(ku) == norm_url(ou):
        keep["url"] = ou
    rank_precision = {None: 0, "year": 1, "month": 2, "day": 3, "time": 4}
    _, kp = parse_dt(keep.get("date") or keep.get("year"))
    _, op = parse_dt(other.get("date") or other.get("year"))
    if rank_precision[op] > rank_precision[kp]:
        keep["date"] = other.get("date")
    if float(other.get("topic_match") or 0) > float(keep.get("topic_match") or 0):
        keep["topic"], keep["topic_match"] = other.get("topic"), other.get("topic_match")


def cmd_rank(args):
    raw = load_json(args.candidates, None)
    if raw is None:
        sys.exit(f"candidates file not found: {args.candidates}")
    items = raw.get("items", raw) if isinstance(raw, dict) else raw
    state = load_state(args.state)
    reported = state["reported"]
    exclude = set()
    if args.exclude and os.path.exists(args.exclude):
        with open(args.exclude, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#"):
                    exclude.update(identity_keys({"url": line} if "://" in line else {"doi": line}))
    start = parse_dt(args.since)[0]
    end = parse_dt(args.until)[0]
    if start is None or end is None:
        sys.exit("--since and --until must be ISO dates or datetimes (use the window from step 1)")

    stats = {"candidates": len(items), "merged_duplicates": 0, "already_reported": 0,
             "excluded": 0, "out_of_window": 0, "off_topic": 0, "missing_url": 0,
             "over_cap": 0, "shown": 0}

    # 1. merge duplicates inside this batch (same DOI, arXiv id, URL or title)
    merged, index = [], {}
    for it in items:
        if not (it.get("url") or it.get("doi")):
            stats["missing_url"] += 1
            continue
        keys = identity_keys(it)
        hit = next((index[k] for k in keys if k in index), None)
        if hit is None:
            merged.append(it)
            hit = len(merged) - 1
        else:
            merge_into(merged[hit], it)
            stats["merged_duplicates"] += 1
        for k in identity_keys(merged[hit]):
            index.setdefault(k, hit)

    # 2. filter against history, exclusions, window and topic; then score
    scored = []
    for it in merged:
        if it.get("url") or it.get("doi"):
            it["url"] = canonical_url(it.get("url"), it.get("doi")) or it.get("url")
        main = norm_url(it.get("url"))
        it["also_on"] = [a for a in it.get("also_on", []) if norm_url(a.get("url")) != main]
        if not it["also_on"]:
            it.pop("also_on")
        keys = identity_keys(it)
        if any(k in reported for k in keys):
            stats["already_reported"] += 1
            continue
        if any(k in exclude for k in keys):
            stats["excluded"] += 1
            continue
        parts, reason = score(it, start, end)
        if reason:
            stats[reason] += 1
            continue
        it["score_parts"] = parts
        it["score"] = round(sum(parts.values()), 1)
        scored.append(it)

    # 3. cap per topic, order topics, assign reference numbers
    order = [t.strip() for t in (args.topic_order or "").split(",") if t.strip()]
    for it in scored:
        if it.get("topic") not in order:
            order.append(it.get("topic"))
    by_topic = {t: [] for t in order}
    for it in sorted(scored, key=lambda x: (-x["score"], x.get("title", ""))):
        by_topic[it.get("topic")].append(it)
    entries, overflow = [], {}
    for t in order:
        shown = by_topic[t][: args.per_topic]
        if len(by_topic[t]) > args.per_topic:
            overflow[t] = len(by_topic[t]) - args.per_topic
            stats["over_cap"] += overflow[t]
        entries.extend(shown)
    for n, it in enumerate(entries, 1):
        it["ref_number"] = n
    stats["shown"] = len(entries)

    eligible = [it for it in entries if it["score_parts"]["topic"] >= 2]  # fewer bullets beat weak ones
    tldr = [it["ref_number"] for it in sorted(eligible, key=lambda x: -x["score"])[: args.tldr]]
    out = {
        "digest_date": end.astimezone().strftime("%Y-%m-%d"),  # local calendar date
        "generated_at": iso(now_utc()),
        "window": {"start": iso(start), "end": iso(end)},
        "topic_order": [t for t in order if by_topic.get(t)],
        "sources": raw.get("sources", {}) if isinstance(raw, dict) else {},
        "stats": stats,
        "overflow_by_topic": overflow,
        "tldr_refs": tldr,
        "entries": entries,
    }
    if args.out and not entries:
        # Nothing new: leave no empty bibliography behind in the output directory.
        print(json.dumps({"out": None, "stats": stats, "tldr_refs": []}, indent=2))
    elif args.out:
        write_json(args.out, out)
        print(json.dumps({"out": args.out, "stats": stats, "tldr_refs": tldr}, indent=2))
    else:
        json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
        sys.stdout.write("\n")


def cmd_commit(args):
    bib = load_json(args.bib, None)
    if bib is None:
        sys.exit(f"bibliography not found: {args.bib}")
    state = load_state(args.state)
    today = datetime.now().astimezone().strftime("%Y-%m-%d")
    added = 0
    for it in bib.get("entries", []):
        for k in identity_keys(it):
            if k not in state["reported"]:
                state["reported"][k] = today
                added += 1
    cutoff = (now_utc() - timedelta(days=args.retain_days)).strftime("%Y-%m-%d")
    before = len(state["reported"])
    state["reported"] = {k: d for k, d in state["reported"].items() if d >= cutoff}
    state["last_run"] = bib.get("window", {}).get("end") or iso(now_utc())
    state["version"] = STATE_VERSION
    write_json(args.state, state)
    print(json.dumps({"state": args.state, "keys_added": added,
                      "keys_pruned": before - len(state["reported"]),
                      "last_run": state["last_run"]}, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    w = sub.add_parser("window", help="compute the lookback window")
    w.add_argument("--state", required=True)
    w.add_argument("--days", type=float)
    w.add_argument("--window", help="duration such as 36h or 2d")
    w.add_argument("--default-days", type=float, default=7)
    w.add_argument("--max-days", type=float, default=30)
    w.set_defaults(func=cmd_window)

    r = sub.add_parser("rank", help="dedupe, score, cap; write bibliography JSON")
    r.add_argument("--state", required=True)
    r.add_argument("--candidates", required=True)
    r.add_argument("--since", required=True)
    r.add_argument("--until", required=True,
                   help="window end from the window step; becomes last_run on commit")
    r.add_argument("--per-topic", type=int, default=5)
    r.add_argument("--tldr", type=int, default=5)
    r.add_argument("--topic-order", help="comma-separated topic tags, in config order")
    r.add_argument("--exclude", help="file of URLs/DOIs to skip, one per line")
    r.add_argument("--out", help="bibliography path; omit to print to stdout")
    r.set_defaults(func=cmd_rank)

    c = sub.add_parser("commit", help="record published items in state.json")
    c.add_argument("--state", required=True)
    c.add_argument("--bib", required=True)
    c.add_argument("--retain-days", type=int, default=45)
    c.set_defaults(func=cmd_commit)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
