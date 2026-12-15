#!/usr/bin/env python3
"""Deterministic helpers for the research-wiki skill (stdlib only).

Subcommands:
  init      create the wiki skeleton (never overwrites existing files)
  manifest  list findings sessions that need compiling, as JSON
  state     mark a session start (in_progress) or complete; updates totals, registry, Recent Activity
  lint      mechanical health checks as a Markdown report (or --json)
  stats     quality metrics as JSON
  index     regenerate index.md tables from article frontmatter
  graph     write a standalone HTML graph of the wiki (viz.html)

Paths come from --wiki / --findings, else the RESEARCH_WIKI_ROOT /
RESEARCH_FINDINGS environment variables, else research/wiki and
research/findings relative to the current directory.
"""

import argparse
import datetime as dt
import json
import os
import re
import shutil
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ROOT_FILES = {"index.md", "log.md", "SCHEMA.md", "synthesis-queue.md", "learnings.md"}
ARTICLE_DIRS = ("topics", "entities", "concepts")
DATE_RE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
MD_LINK_RE = re.compile(r"\]\(([^)\s#]+?\.md)(?:#[^)]*)?\)")
WIKI_LINK_RE = re.compile(r"\[\[([^\]|#]+)(?:[#|][^\]]*)?\]\]")


# ---------------------------------------------------------------- frontmatter

def _scalar(raw):
    s = raw.strip()
    if not s:
        return ""
    if s[0] in "\"'" and s[-1:] == s[0] and len(s) >= 2:
        return s[1:-1]
    if " #" in s:
        s = s.split(" #", 1)[0].rstrip()
    low = s.lower()
    if low in ("null", "~", "none"):
        return None
    if low in ("true", "false"):
        return low == "true"
    if re.fullmatch(r"-?\d+", s):
        return int(s)
    if re.fullmatch(r"-?\d+\.\d+", s):
        return float(s)
    return s


def _inline_list(raw):
    inner = raw.strip()[1:]
    inner = inner[: inner.rfind("]")] if "]" in inner else inner
    items, buf, quote = [], "", None
    for ch in inner:
        if quote:
            if ch == quote:
                quote = None
            buf += ch
        elif ch in "\"'":
            quote = ch
            buf += ch
        elif ch == ",":
            items.append(buf)
            buf = ""
        else:
            buf += ch
    if buf.strip():
        items.append(buf)
    return [v for v in (_scalar(i) for i in items) if v not in ("", None)]


def parse_frontmatter(text):
    """Parse a simple YAML subset: scalars, inline lists, block lists."""
    if not text.startswith("---"):
        return {}, text
    end = re.search(r"\n---[ \t]*(\n|$)", text[3:])
    if not end:
        return {}, text
    block = text[3 : 3 + end.start()]
    body = text[3 + end.end() :]
    data, list_key = {}, None
    for line in block.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = re.match(r"^\s*-\s+(.*)$", line)
        if item and list_key:
            val = _scalar(item.group(1))
            if val not in ("", None):
                data[list_key].append(val)
            continue
        m = re.match(r"^([A-Za-z_][\w-]*):\s*(.*)$", line)
        if not m:
            continue
        key, val = m.group(1), m.group(2)
        if val.strip() == "" or val.strip().startswith("#"):
            data[key] = []
            list_key = key
        elif val.strip().startswith("["):
            data[key] = _inline_list(val)
            list_key = None
        else:
            data[key] = _scalar(val)
            list_key = None
    return data, body


def as_list(v):
    if v is None or v == "":
        return []
    return v if isinstance(v, list) else [v]


def as_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def parse_date(v):
    if isinstance(v, (dt.date, dt.datetime)):
        return v
    if not v:
        return None
    s = str(v)
    try:
        if "T" in s:
            return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        return dt.date.fromisoformat(s[:10])
    except ValueError:
        return None


def date_part(d):
    return d.date() if isinstance(d, dt.datetime) else d


# ---------------------------------------------------------------- wiki model

def resolve_paths(args):
    wiki = Path(args.wiki or os.environ.get("RESEARCH_WIKI_ROOT") or "research/wiki")
    findings = Path(args.findings or os.environ.get("RESEARCH_FINDINGS") or "research/findings")
    return wiki, findings


def load_articles(wiki):
    if not wiki.is_dir():
        sys.exit(f"wiki not found: {wiki} (run init, or pass --wiki)")
    arts = {}
    for path in sorted(wiki.rglob("*.md")):
        rel = path.relative_to(wiki).as_posix()
        if "/" not in rel or rel.split("/")[0].startswith("."):
            continue  # root-level control files and hidden dirs are not articles
        text = path.read_text(encoding="utf-8", errors="replace")
        fm, body = parse_frontmatter(text)
        arts[rel] = {"path": path, "rel": rel, "fm": fm, "body": body}
    by_stem = {}
    for rel in arts:
        by_stem.setdefault(Path(rel).stem, []).append(rel)
    for rel, a in arts.items():
        a["links"], a["broken"] = outbound_links(wiki, a, arts, by_stem)
    return arts


def norm_ref(ref):
    ref = str(ref).strip().lstrip("./")
    return ref if ref.endswith(".md") else ref + ".md"


def outbound_links(wiki, art, arts, by_stem):
    links, broken = set(), set()
    for ref in as_list(art["fm"].get("related")):
        r = norm_ref(ref)
        if r in arts:
            links.add(r)
        elif Path(r).stem in by_stem and len(by_stem[Path(r).stem]) == 1:
            links.add(by_stem[Path(r).stem][0])
        else:
            broken.add(str(ref))
    base = art["path"].parent
    for target in MD_LINK_RE.findall(art["body"]):
        if re.match(r"^[a-z]+://", target):
            continue
        try:
            rel = (base / target).resolve().relative_to(wiki.resolve()).as_posix()
        except ValueError:
            continue  # points outside the wiki (e.g. raw findings)
        if rel in arts:
            links.add(rel)
        elif rel not in ROOT_FILES:
            broken.add(target)
    for name in WIKI_LINK_RE.findall(art["body"]):
        stem = Path(name.strip()).stem
        hits = by_stem.get(stem, [])
        if len(hits) == 1:
            links.add(hits[0])
        else:
            broken.add(f"[[{name}]]")
    links.discard(art["rel"])
    return links, broken


def art_sessions(fm):
    return [str(x) for x in as_list(fm.get("sessions") or fm.get("session_slugs"))]


def is_derived(a):
    return str(a["fm"].get("provenance", "")).lower() == "derived" or art_type(a) == "synthesis"


def art_type(a):
    t = a["fm"].get("type")
    if t:
        return str(t)
    top = a["rel"].split("/")[0]
    return {"topics": "topic", "entities": "entity", "concepts": "concept"}.get(top, top)


def inbound_map(arts):
    inbound = {rel: set() for rel in arts}
    for rel, a in arts.items():
        for t in a["links"]:
            inbound[t].add(rel)
    return inbound


def metrics(arts):
    n = len(arts)
    inbound = inbound_map(arts)
    out_total = sum(len(a["links"]) for a in arts.values())
    papers = sum(as_int(a["fm"].get("papers")) for a in arts.values())
    by_type = {}
    for a in arts.values():
        by_type[art_type(a)] = by_type.get(art_type(a), 0) + 1
    return {
        "article_count": n,
        "by_type": by_type,
        "concept_count": by_type.get("concept", 0),
        "orphan_count": sum(1 for r in arts if not inbound[r]),
        "cross_ref_density": round(out_total / n, 2) if n else 0.0,
        "avg_papers_per_article": round(papers / n, 2) if n else 0.0,
        "compile_date": dt.date.today().isoformat(),
    }


# ---------------------------------------------------------------- init

LEARNINGS_TEMPLATE = """# Research Wiki Learnings

Read at the start of every research-wiki run. Append only under the write rules
in the skill (recurring evidence, never a single occurrence).

## False Positives
<!-- "Pattern" - why it is routine - discovered YYYY-MM-DD -->

## Routing Conventions
<!-- "Term or slug" -> target article or rule - confirmed YYYY-MM-DD -->

## Compile Calibration
<!-- "Rule" - context - discovered YYYY-MM-DD -->

## Metrics

| Date | Operation | Connections flagged | True positives | False positives | Precision |
|------|-----------|---------------------|----------------|-----------------|-----------|
"""

INDEX_TEMPLATE = """# Research Wiki Index

Topics: 0 | Entities: 0 | Concepts: 0 | Synthesis: 0 | Last compiled: never

## Recent Activity
"""


def cmd_init(args):
    wiki, findings = resolve_paths(args)
    created = []
    for d in [wiki / x for x in ARTICLE_DIRS] + [findings]:
        if not d.exists():
            d.mkdir(parents=True)
            created.append(str(d) + "/")
    state = {
        "version": 1,
        "last_compiled": None,
        "processed_sessions": {},
        "entity_registry": [],
        "total_sessions_compiled": 0,
        "total_articles": 0,
        "quality_metrics": None,
    }
    files = {
        "SCHEMA.md": None,
        "index.md": INDEX_TEMPLATE,
        "log.md": "# Research Wiki Log\n",
        "synthesis-queue.md": "# Synthesis Queue\n",
        "learnings.md": LEARNINGS_TEMPLATE,
        "aliases.json": "{}\n",
        "pending-aliases.json": "[]\n",
        ".compile-state.json": json.dumps(state, indent=2) + "\n",
    }
    for name, content in files.items():
        dest = wiki / name
        if dest.exists():
            continue
        if name == "SCHEMA.md":
            shutil.copyfile(SKILL_DIR / "references" / "wiki-schema.md", dest)
        else:
            dest.write_text(content, encoding="utf-8")
        created.append(str(dest))
    print(json.dumps({"wiki": str(wiki), "findings": str(findings), "created": created}, indent=2))


# ---------------------------------------------------------------- manifest

def session_key(path):
    """Session key = file stem without any '--part' suffix: 'YYYY-MM-DD-<slug>'."""
    key = path.stem.split("--", 1)[0]
    m = DATE_RE.match(key)
    return key, (m.group(1) if m else None)


def session_date(key):
    m = DATE_RE.match(str(key or ""))
    return dt.date.fromisoformat(m.group(1)) if m else None


def load_state(wiki):
    p = wiki / ".compile-state.json"
    if not p.exists() or not p.read_text().strip():
        return {}
    return json.loads(p.read_text())


def save_state(wiki, state):
    p = wiki / ".compile-state.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
    tmp.replace(p)


def find_sessions(findings):
    groups = {}
    for p in sorted(findings.iterdir()):
        if p.suffix.lower() not in (".json", ".md") or p.name.startswith((".", "_")):
            continue
        if p.stem.endswith("-plan"):
            continue
        key, date = session_key(p)
        g = groups.setdefault(key, {"session": key, "date": date, "files": []})
        g["files"].append(p.as_posix())
    return groups


def select_sessions(groups, wanted):
    """Match a full session key, or a bare slug (may match several dated sessions)."""
    if wanted in groups:
        return [wanted]
    return [k for k in groups if DATE_RE.match(k) and DATE_RE.match(k).group(2) == wanted]


def cmd_manifest(args):
    wiki, findings = resolve_paths(args)
    if not findings.exists():
        sys.exit(f"findings directory not found: {findings}")
    state = load_state(wiki)
    done = state.get("processed_sessions", {}) or {}
    groups = find_sessions(findings)
    chosen = set(select_sessions(groups, args.session)) if args.session else None
    if args.session and not chosen:
        sys.exit(f"no findings for session: {args.session}")
    now = dt.datetime.now(dt.timezone.utc)
    out = []
    for key, g in groups.items():
        if chosen is not None and key not in chosen:
            continue
        rec = done.get(key)
        reason = None
        if args.full or args.session:
            reason = "forced"
        elif not rec:
            reason = "new"
        elif rec.get("status") == "in_progress":
            started = parse_date(rec.get("compiled_at"))
            if isinstance(started, dt.datetime):
                if started.tzinfo is None:
                    started = started.replace(tzinfo=dt.timezone.utc)
                if now - started > dt.timedelta(minutes=30):
                    reason = "stale in_progress (treat as failed)"
            else:
                reason = "in_progress without timestamp"
        else:
            known = set(rec.get("files", []))
            extra = [f for f in g["files"] if f not in known and Path(f).name not in {Path(k).name for k in known}]
            compiled = parse_date(rec.get("compiled_at"))
            if extra:
                reason = "new file(s): " + ", ".join(Path(f).name for f in extra)
            elif isinstance(compiled, dt.datetime):
                if compiled.tzinfo is None:
                    compiled = compiled.replace(tzinfo=dt.timezone.utc)
                newer = [f for f in g["files"]
                         if dt.datetime.fromtimestamp(Path(f).stat().st_mtime, dt.timezone.utc)
                         > compiled + dt.timedelta(seconds=2)]  # compiled_at is stored to the second
                if newer:
                    reason = "modified since compile: " + ", ".join(Path(f).name for f in newer)
        if reason:
            out.append({**g, "reason": reason})
    out.sort(key=lambda g: (g["date"] or "9999", g["session"]))
    print(json.dumps(out, indent=2))


# ---------------------------------------------------------------- state

RECENT_KEEP = 20


def add_recent(wiki, line):
    idx = wiki / "index.md"
    text = idx.read_text(encoding="utf-8") if idx.exists() else INDEX_TEMPLATE
    if "## Recent Activity" not in text:
        text = text.rstrip() + "\n\n## Recent Activity\n"
    head, recent = text.split("## Recent Activity", 1)
    items = [l for l in recent.splitlines() if l.startswith("- ")] + [line]
    idx.write_text(head + "## Recent Activity\n" + "\n".join(items[-RECENT_KEEP:]) + "\n", encoding="utf-8")


def cmd_state(args):
    wiki, findings = resolve_paths(args)
    if not wiki.is_dir():
        sys.exit(f"wiki not found: {wiki} (run init, or pass --wiki)")
    state = load_state(wiki) or {}
    sessions = state.setdefault("processed_sessions", {})
    registry = state.setdefault("entity_registry", [])
    groups = find_sessions(findings) if findings.exists() else {}
    if args.session not in groups:
        sys.exit(f"no findings for session key {args.session!r}; use the full YYYY-MM-DD-<slug> key from manifest")
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    rec = sessions.setdefault(args.session, {})
    rec["files"] = groups[args.session]["files"]
    rec["compiled_at"] = now
    if args.action == "start":
        rec["status"] = "in_progress"
        save_state(wiki, state)
        print(json.dumps({"session": args.session, "status": "in_progress"}))
        return
    created, updated = args.created or [], args.updated or []
    rec["status"] = "complete"
    rec["articles_touched"] = sorted(set(rec.get("articles_touched", [])) | set(created) | set(updated))
    rec["routing"] = args.routing
    for rel in created:
        slug = Path(rel).stem
        if slug not in registry:
            registry.append(slug)
    arts = load_articles(wiki)
    state["last_compiled"] = dt.date.today().isoformat()
    state["total_sessions_compiled"] = sum(1 for s in sessions.values() if s.get("status") == "complete")
    state["total_articles"] = len(arts)
    state["quality_metrics"] = metrics(arts)
    save_state(wiki, state)
    fmt = lambda xs: ", ".join(xs) if xs else "none"
    add_recent(wiki, f"- {dt.date.today()} | compile | {args.session} | created: {fmt(created)} | updated: {fmt(updated)}")
    print(json.dumps({"session": args.session, "status": "complete", "registered": [Path(c).stem for c in created],
                      "quality_metrics": state["quality_metrics"]}, indent=2))


# ---------------------------------------------------------------- lint

def lint(wiki, arts, max_age_days):
    inbound = inbound_map(arts)
    neighbors = {rel: set(arts[rel]["links"]) | inbound[rel] for rel in arts}
    today = dt.date.today()
    r = {k: [] for k in ("drift", "stubs", "stale_pages", "orphans", "coverage", "staleness",
                         "provenance", "broken_links", "index_drift", "missing_sources")}

    lows = [(len(inbound[rel]), rel) for rel, a in arts.items()
            if str(a["fm"].get("confidence", "")).lower() == "low" and inbound[rel] and not is_derived(a)]
    for n, rel in sorted(lows, reverse=True)[:10]:
        r["drift"].append(f"[{rel}]({rel}) - inbound links: {n}, papers: {as_int(arts[rel]['fm'].get('papers'))}, confidence: low")

    for rel, a in arts.items():
        fm = a["fm"]
        if not is_derived(a) and str(fm.get("confidence", "")).lower() == "low" and as_int(fm.get("papers")) == 0:
            r["stubs"].append(f"[{rel}]({rel}) - papers: 0, confidence: low, inbound links: {len(inbound[rel])}")
        if not inbound[rel]:
            r["orphans"].append(f"[{rel}]({rel}) - no inbound links")

        cdate = parse_date(fm.get("compile_date"))
        for src in as_list(fm.get("compiled_from")):
            sp = Path(str(src))
            if not sp.exists():
                r["missing_sources"].append(f"[{rel}]({rel}) - compiled_from not found: {src}")
                continue
            if cdate is None:
                continue
            mtime = dt.datetime.fromtimestamp(sp.stat().st_mtime).astimezone()  # local time
            if isinstance(cdate, dt.datetime):
                c = cdate if cdate.tzinfo else cdate.astimezone()
                stale = mtime > c
            else:
                stale = mtime.date() > cdate  # compile_date is a local calendar date
            if stale:
                r["stale_pages"].append(f"[{rel}]({rel}) - compile_date: {fm.get('compile_date')}, {sp.name} modified {mtime.date()}")

        heading = "(top)"
        for line in a["body"].splitlines():
            if line.startswith("#"):
                heading = line.lstrip("#").strip()
            if "[coverage: low" in line:
                r["coverage"].append(f"[{rel}]({rel}) > {heading}")

        last = session_date(fm.get("last_session")) or date_part(parse_date(fm.get("compile_date")))
        mine = set(art_sessions(fm))
        if last:
            newer = sorted({(s, n) for n in neighbors[rel] for s in art_sessions(arts[n]["fm"])
                            if s not in mine and session_date(s) and session_date(s) > last})
            if newer:
                shown = ", ".join(f"{s} in {n}" for s, n in newer[:3]) + (" ..." if len(newer) > 3 else "")
                r["staleness"].append(f"[{rel}]({rel}) - last session {fm.get('last_session') or last}; newer evidence in linked articles: {shown}")
            elif (today - last).days > max_age_days:
                r["staleness"].append(f"[{rel}]({rel}) - last evidence {last} ({(today - last).days} days old, limit {max_age_days})")

        for b in sorted(a["broken"]):
            r["broken_links"].append(f"[{rel}]({rel}) -> {b}")

    def has_primary(rel, seen):
        a = arts.get(rel)
        if a is None or rel in seen:
            return False
        fm = a["fm"]
        derived = str(fm.get("provenance", "")).lower() == "derived" or art_type(a) == "synthesis"
        if not derived:
            return True
        return any(has_primary(norm_ref(d), seen | {rel}) for d in as_list(fm.get("derived_from")))

    for rel, a in arts.items():
        fm = a["fm"]
        derived = str(fm.get("provenance", "")).lower() == "derived" or art_type(a) == "synthesis"
        if not derived:
            continue
        df = [norm_ref(d) for d in as_list(fm.get("derived_from"))]
        if not df:
            r["provenance"].append(f"[{rel}]({rel}) - derived/synthesis with empty derived_from")
            continue
        missing = [d for d in df if d not in arts]
        if missing:
            r["provenance"].append(f"[{rel}]({rel}) - derived_from targets missing: {', '.join(missing)}")
        elif not has_primary(rel, set()):
            r["provenance"].append(f"[{rel}]({rel}) - no primary article anywhere in its derivation chain (circular or derived-only)")
        else:
            union = {str(x).lower() for d in df for x in as_list(arts[d]["fm"].get("sources"))}
            if union and as_int(fm.get("papers")) != len(union):
                r["provenance"].append(f"[{rel}]({rel}) - papers is {as_int(fm.get('papers'))}, expected {len(union)} (union of underlying articles' sources)")

    idx = wiki / "index.md"
    if idx.exists():
        listed = {norm_ref(t) for t in MD_LINK_RE.findall(idx.read_text(encoding="utf-8"))}
        for rel in sorted(set(arts) - listed):
            r["index_drift"].append(f"{rel} - article not in index.md")
        for rel in sorted(listed - set(arts) - ROOT_FILES):
            r["index_drift"].append(f"{rel} - index.md row points to a missing file")

    alias_warning = None
    pa = wiki / "pending-aliases.json"
    if pa.exists():
        try:
            entries = json.loads(pa.read_text() or "[]")
            old = [e for e in entries if e.get("state") == "proposed"
                   and parse_date(e.get("proposed_date"))
                   and (today - date_part(parse_date(e["proposed_date"]))).days > 14]
            if len(old) > 10:
                alias_warning = f"{len(old)} aliases have been proposed for more than 14 days - review pending-aliases.json"
        except (json.JSONDecodeError, AttributeError):
            alias_warning = "pending-aliases.json is not a valid JSON list"
    return r, alias_warning


SECTIONS = [
    ("drift", "High-Risk Drift Multipliers (high inbound, low confidence)"),
    ("stubs", "Stubs"),
    ("stale_pages", "Stale Pages (source findings newer than compile_date)"),
    ("missing_sources", "Missing Source Files"),
    ("orphans", "Orphans"),
    ("coverage", "Coverage Gaps"),
    ("staleness", "Stale Evidence (newer linked evidence, or older than --max-age-days)"),
    ("provenance", "Provenance Issues"),
    ("broken_links", "Broken Links"),
    ("index_drift", "Index Drift"),
]


def cmd_lint(args):
    wiki, _ = resolve_paths(args)
    arts = load_articles(wiki)
    r, alias_warning = lint(wiki, arts, args.max_age_days)
    m = metrics(arts)
    if args.json:
        print(json.dumps({"metrics": m, "checks": r, "alias_warning": alias_warning}, indent=2))
        return
    lines = [f"# Wiki Lint Report (mechanical checks) - {dt.date.today()}", "", "## Summary",
             f"- Articles checked: {m['article_count']}"]
    lines += [f"- {title}: {len(r[key])}" for key, title in SECTIONS]
    lines.append(f"- Alias warning: {alias_warning or 'none'}")
    lines.append(f"- Metrics: orphans={m['orphan_count']}, cross_ref_density={m['cross_ref_density']}, "
                 f"avg_papers={m['avg_papers_per_article']}, concepts={m['concept_count']}")
    for key, title in SECTIONS:
        if r[key]:
            lines += ["", f"## {title}"] + [f"- {x}" for x in r[key]]
    print("\n".join(lines))


def cmd_stats(args):
    wiki, _ = resolve_paths(args)
    print(json.dumps(metrics(load_articles(wiki)), indent=2))


# ---------------------------------------------------------------- index

def summary_of(a):
    s = a["fm"].get("summary")
    if s:
        return str(s)
    for para in re.split(r"\n\s*\n", a["body"]):
        p = para.strip()
        if p and not p.startswith(("#", ">", "|", "-", "*", "<!--")):
            p = re.sub(r"\s+", " ", p)
            return p[:117] + "..." if len(p) > 120 else p
    return ""


def cmd_index(args):
    wiki, _ = resolve_paths(args)
    arts = load_articles(wiki)
    idx = wiki / "index.md"
    recent = "## Recent Activity\n"
    if idx.exists():
        old = idx.read_text(encoding="utf-8")
        pos = old.find("## Recent Activity")
        if pos >= 0:
            items = [l for l in old[pos:].splitlines() if l.startswith("- ")][-RECENT_KEEP:]
            recent = "## Recent Activity\n" + "".join(l + "\n" for l in items)
    groups = {"topic": [], "entity": [], "concept": [], "synthesis": []}
    for rel, a in arts.items():
        groups.setdefault(art_type(a), []).append(a)
    state = load_state(wiki)
    titles = {"topic": "Topics", "entity": "Entities", "concept": "Concepts", "synthesis": "Synthesis"}
    head = " | ".join(f"{titles.get(k, k.capitalize())}: {len(v)}" for k, v in groups.items())
    out = ["# Research Wiki Index", "",
           f"{head} | Last compiled: {state.get('last_compiled') or 'never'}", ""]
    for kind, items in groups.items():
        if not items:
            continue
        out += [f"## {titles.get(kind, kind.capitalize())}", "",
                "| Article | Summary | Papers | Sessions | Last session | Confidence |",
                "|---------|---------|--------|----------|--------------|------------|"]
        for a in sorted(items, key=lambda a: str(a["fm"].get("title") or a["rel"]).lower()):
            fm = a["fm"]
            title = str(fm.get("title") or Path(a["rel"]).stem).replace("|", "/")
            out.append(f"| [{title}]({a['rel']}) | {summary_of(a).replace('|', '/')} | {as_int(fm.get('papers'))} | "
                       f"{len(art_sessions(fm))} | {fm.get('last_session') or ''} | {fm.get('confidence') or ''} |")
        out.append("")
    out.append(recent)
    if args.dry_run:
        print("\n".join(out))
    else:
        idx.write_text("\n".join(out), encoding="utf-8")
        print(json.dumps({"index": str(idx), "articles": len(arts)}))


# ---------------------------------------------------------------- graph

GRAPH_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Research Wiki Graph</title>
<style>
:root{--bg:#fafaf9;--fg:#1c1917;--muted:#78716c;--panel:#fff;--line:#d6d3d1}
@media (prefers-color-scheme: dark){:root{--bg:#1c1917;--fg:#f5f5f4;--muted:#a8a29e;--panel:#292524;--line:#44403c}}
body{margin:0;font:14px system-ui,sans-serif;background:var(--bg);color:var(--fg)}
header{display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line)}
header label{color:var(--muted)} svg{width:100vw;height:calc(100vh - 50px);display:block}
#panel{position:fixed;right:16px;bottom:16px;max-width:360px;background:var(--panel);border:1px solid var(--line);
border-radius:8px;padding:12px 14px;display:none} #panel h3{margin:0 0 6px} #panel p{margin:4px 0;color:var(--muted)}
</style></head><body>
<header><strong>Research Wiki</strong><span id="filters"></span></header>
<svg></svg><div id="panel"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/d3/7.9.0/d3.min.js"
 integrity="sha512-vc58qvvBdrDR4etbxMdlTt4GBQk1qjvyORR2nrsPsFPyrs+/u5c3+1Ct6upOgdZoIl7eq6k3a1UPDSNAQi/32A=="
 crossorigin="anonymous" referrerpolicy="no-referrer"></script>
<script>
const DATA = __DATA__;
const COLORS = {topic:"#2563eb", entity:"#16a34a", concept:"#ea580c", synthesis:"#9333ea"};
const color = t => COLORS[t] || "#78716c";
const on = {type:new Set(DATA.nodes.map(n=>n.type)), confidence:new Set(DATA.nodes.map(n=>n.confidence))};
const f = document.getElementById("filters");
for (const dim of ["type","confidence"]) for (const v of on[dim]) {
  const l = document.createElement("label"), box = document.createElement("input");
  box.type = "checkbox"; box.checked = true;
  box.onchange = e => { e.target.checked ? on[dim].add(v) : on[dim].delete(v); apply(); };
  l.append(box, document.createTextNode(` ${dim}: ${v||"unset"} `));
  f.appendChild(l);
}
const svg = d3.select("svg"), g = svg.append("g");
svg.call(d3.zoom().on("zoom", e => g.attr("transform", e.transform)));
const w = innerWidth, h = innerHeight - 50;
const sim = d3.forceSimulation(DATA.nodes)
  .force("link", d3.forceLink(DATA.links).id(d => d.id).distance(70))
  .force("charge", d3.forceManyBody().strength(-160))
  .force("center", d3.forceCenter(w/2, h/2));
const link = g.append("g").attr("stroke", "#a8a29e").attr("stroke-opacity", .5)
  .selectAll("line").data(DATA.links).join("line");
const node = g.append("g").selectAll("circle").data(DATA.nodes).join("circle")
  .attr("r", d => 5 + Math.sqrt(d.papers || 0) * 2).attr("fill", d => color(d.type))
  .call(d3.drag().on("start", (e,d)=>{if(!e.active)sim.alphaTarget(.3).restart();d.fx=d.x;d.fy=d.y;})
    .on("drag", (e,d)=>{d.fx=e.x;d.fy=e.y;}).on("end", (e,d)=>{if(!e.active)sim.alphaTarget(0);d.fx=null;d.fy=null;}))
  .on("click", (e,d) => { const p = document.getElementById("panel"); p.style.display = "block";
    p.innerHTML = ""; const t = document.createElement("h3"); t.textContent = d.title; p.appendChild(t);
    for (const s of [d.id, `${d.type} | papers ${d.papers} | sessions ${d.sessions} | confidence ${d.confidence||"unset"}`, d.summary])
      { const q = document.createElement("p"); q.textContent = s; p.appendChild(q); } });
node.append("title").text(d => `${d.title}\\npapers: ${d.papers}, sessions: ${d.sessions}, confidence: ${d.confidence||"unset"}`);
const label = g.append("g").selectAll("text").data(DATA.nodes).join("text")
  .text(d => d.title).attr("font-size", 10).attr("dx", 8).attr("dy", 3).attr("fill", "currentColor");
sim.on("tick", () => {
  link.attr("x1", d=>d.source.x).attr("y1", d=>d.source.y).attr("x2", d=>d.target.x).attr("y2", d=>d.target.y);
  node.attr("cx", d=>d.x).attr("cy", d=>d.y); label.attr("x", d=>d.x).attr("y", d=>d.y);
});
function apply(){
  const vis = d => on.type.has(d.type) && on.confidence.has(d.confidence);
  node.attr("display", d => vis(d) ? null : "none"); label.attr("display", d => vis(d) ? null : "none");
  link.attr("display", d => vis(d.source) && vis(d.target) ? null : "none");
}
</script></body></html>
"""


def cmd_graph(args):
    wiki, _ = resolve_paths(args)
    arts = load_articles(wiki)
    nodes = [{"id": rel, "title": str(a["fm"].get("title") or Path(rel).stem), "type": art_type(a),
              "papers": as_int(a["fm"].get("papers")), "sessions": len(art_sessions(a["fm"])),
              "confidence": str(a["fm"].get("confidence") or ""), "summary": summary_of(a)}
             for rel, a in arts.items()]
    links = [{"source": rel, "target": t} for rel, a in arts.items() for t in sorted(a["links"])]
    data = json.dumps({"nodes": nodes, "links": links}).replace("</", "<\\/")
    out = Path(args.out) if args.out else wiki / "viz.html"
    out.write_text(GRAPH_HTML.replace("__DATA__", data), encoding="utf-8")
    print(json.dumps({"graph": str(out), "nodes": len(nodes), "links": len(links)}))


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wiki", help="wiki root (default: $RESEARCH_WIKI_ROOT or research/wiki)")
    ap.add_argument("--findings", help="findings dir (default: $RESEARCH_FINDINGS or research/findings)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init").set_defaults(fn=cmd_init)
    p = sub.add_parser("manifest")
    p.add_argument("--full", action="store_true", help="include every session")
    p.add_argument("--session", help="only this session key (or every dated session with this slug)")
    p.set_defaults(fn=cmd_manifest)
    p = sub.add_parser("lint")
    p.add_argument("--max-age-days", type=int, default=180,
                   help="flag pages whose newest evidence is older than this (default 180)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_lint)
    p = sub.add_parser("state", help="mark a session in_progress or complete")
    p.add_argument("action", choices=["start", "complete"])
    p.add_argument("session", help="full session key, e.g. 2026-03-30-rag-evaluation")
    p.add_argument("--created", nargs="*", help="article paths created (relative to wiki root)")
    p.add_argument("--updated", nargs="*", help="article paths updated (relative to wiki root)")
    p.add_argument("--routing", choices=["aliases", "full", "partial"], default="aliases")
    p.set_defaults(fn=cmd_state)
    sub.add_parser("stats").set_defaults(fn=cmd_stats)
    p = sub.add_parser("index")
    p.add_argument("--dry-run", action="store_true", help="print instead of writing")
    p.set_defaults(fn=cmd_index)
    p = sub.add_parser("graph")
    p.add_argument("--out", help="output HTML path (default: <wiki>/viz.html)")
    p.set_defaults(fn=cmd_graph)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
