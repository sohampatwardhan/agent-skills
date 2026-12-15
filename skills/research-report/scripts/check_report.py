#!/usr/bin/env python3
"""Lint a composed research report (Markdown or HTML) before sharing it.

Usage: check_report.py <file> [--public]

Errors (exit 1): leftover placeholders ({TITLE}, {slug}, {NN}, ...), citations
with no bibliography entry, private HTML without a noindex robots meta tag,
HTML without <title>.
Warnings (exit 0): bibliography entries never cited, malformed DOIs, external
resources or CSS url() loads that break self-containment, inline style
attributes, TODO markers.

Standard library only. Works with numbered citations like [3], [3, 5], [3-5].
Bracketed numbers of 1000 or more (years such as [2019-2021]) are ignored.
"""
import html
import re
import sys
from pathlib import Path

BIB_HEADING = re.compile(r"^(bibliography|references|works cited|sources)\s*$", re.I)
# Template placeholders: {TITLE}, {slug}, {Heading}, {NN}, {Short Label}.
# No colons or semicolons, so CSS rules and YAML flow maps do not match.
MARKER = re.compile(r"\{[A-Za-z][A-Za-z0-9_\- ]{0,40}\}")
MAX_CITE = 999
CITE = re.compile(r"\[(\d+(?:\s*[-,–]\s*\d+)*)\]")
DOI = re.compile(r"\b10\.\d+/[^\s\"'<>)\]]+")
DOI_OK = re.compile(r"^10\.\d{4,9}/[-._;()/:A-Za-z0-9]+$")
TODO = re.compile(r"\b(TODO|TBD|FIXME|lorem ipsum)\b", re.I)


def expand(group):
    nums = set()
    for part in re.split(r"\s*,\s*", group):
        bounds = re.split(r"\s*[-–]\s*", part)
        if len(bounds) == 2 and all(b.isdigit() for b in bounds):
            lo, hi = int(bounds[0]), int(bounds[1])
            if 0 < hi - lo < 200:
                nums.update(range(lo, hi + 1))
                continue
        nums.update(int(b) for b in bounds if b.isdigit())
    return {n for n in nums if 0 < n <= MAX_CITE}


def split_markdown(text):
    """Return (body, bibliography) split at the bibliography heading."""
    text = re.sub(r"```.*?```", "", text, flags=re.S)  # ignore code fences
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = re.match(r"^#{1,6}\s+(.*)$", line)
        if m and BIB_HEADING.match(m.group(1).strip()):
            end = len(lines)
            level = len(line) - len(line.lstrip("#"))
            for j in range(i + 1, len(lines)):
                n = re.match(r"^(#{1,6})\s", lines[j])
                if n and len(n.group(1)) <= level:
                    end = j
                    break
            return "\n".join(lines[:i] + lines[end:]), "\n".join(lines[i + 1:end])
    return text, ""


def md_entries(bib):
    """Numbers of entries written as "[3] ...", "- [3] ..." or "3. ..."."""
    return {int(n) for n in re.findall(r"^\s*(?:[-*]\s*)?\[?(\d+)[\].]\s", bib, re.M)}


def check(path, public):
    raw = Path(path).read_text(encoding="utf-8")
    is_html = path.lower().endswith((".html", ".htm"))
    errors, warnings = [], []

    if is_html:
        scan = re.sub(r"<(script|style)\b.*?</\1>", "", raw, flags=re.S | re.I)
    else:
        scan = re.sub(r"```.*?```", "", raw, flags=re.S)
    for m in sorted(set(MARKER.findall(scan))):
        errors.append(f"template placeholder left in file: {m}")

    if is_html:
        head = raw.split("</head>", 1)[0].lower()
        if "<title>" not in head or re.search(r"<title>\s*</title>", head):
            errors.append("missing or empty <title>")
        robots = re.search(r'<meta[^>]+name=["\']robots["\'][^>]*>', head)
        if not public and not (robots and "noindex" in robots.group(0)):
            errors.append('private report lacks <meta name="robots" content="noindex, nofollow">')
        for m in re.finditer(r'<(script|link|img|iframe|source)\b[^>]*\b(src|href)=["\'](https?:)?//[^"\']+', raw, re.I):
            warnings.append(f"external resource (breaks self-containment): {m.group(0)[:90]}")
        for m in sorted(set(re.findall(r"url\(\s*['\"]?(https?:[^'\")\s]*)", raw, re.I))):
            warnings.append(f"external url() in CSS (breaks self-containment): {m[:90]}")
        if re.search(r"<body\b.*?\sstyle=[\"']", raw, re.S | re.I):
            warnings.append("inline style= attribute found; use stylesheet classes")
        entries = {int(n) for n in re.findall(r'id=["\']ref-(\d+)["\']', raw)}
        body_html = re.sub(r'<ol class="refs".*?</ol>', "", raw, flags=re.S)
        body_html = re.sub(r"<(script|style)\b.*?</\1>", "", body_html, flags=re.S | re.I)
        body = html.unescape(re.sub(r"<[^>]+>", " ", body_html))
        if not entries and re.search(r"<h2[^>]*>\s*(bibliography|references|works cited|sources)\s*</h2>", raw, re.I):
            warnings.append('bibliography found but entries lack id="ref-N"; citation cross-check skipped')
            entries = None
    else:
        body, bib = split_markdown(raw)
        entries = md_entries(bib) if bib else set()

    cited = set()
    for m in CITE.finditer(body):
        # skip Markdown link text like [1](url) and footnote-like [^1]
        if body[m.end():m.end() + 1] == "(":
            continue
        cited |= expand(m.group(1))

    if entries is not None:
        if cited and not entries:
            errors.append("citations found but no bibliography entries detected")
        else:
            missing = sorted(cited - entries)
            unused = sorted(entries - cited)
            if missing:
                errors.append(f"cited but not in bibliography: {missing}")
            if unused:
                warnings.append(f"in bibliography but never cited: {unused}")

    for d in sorted(set(DOI.findall(raw))):
        d = d.rstrip(".,;")
        if not DOI_OK.match(d):
            warnings.append(f"suspicious DOI: {d}")

    for m in sorted(set(t.group(0) for t in TODO.finditer(body))):
        warnings.append(f"unfinished marker in text: {m}")

    return errors, warnings


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if len(args) != 1 or not Path(args[0]).is_file():
        print(__doc__.strip().splitlines()[2])
        return 2
    errors, warnings = check(args[0], "--public" in argv)
    for e in errors:
        print(f"ERROR   {e}")
    for w in warnings:
        print(f"WARN    {w}")
    print(f"{len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
