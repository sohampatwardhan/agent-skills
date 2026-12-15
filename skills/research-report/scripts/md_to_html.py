#!/usr/bin/env python3
"""Render a research-report Markdown file into the skill's HTML templates.

Usage: md_to_html.py <report.md> [--deck] [--public] [-o <out.html>]

  --deck     use the slide-deck template instead of the long-form document
  --public   drop the noindex robots meta tag (only after the user confirms)
  -o         output path (default: same folder and slug as the input, .html)

Reads both templates from ../references/html-templates.md, so that file stays
the single source of truth. Standard library only.

Handles: YAML frontmatter (title, date, sources, evidence), headings, paragraphs,
nested lists, tables, blockquotes, code fences, horizontal rules, bold, italic,
inline code, links, bare URLs, numbered citations [3] / [3, 5] / [3-5],
"**Evidence:** High" and "**Priority:** Critical" badges, finding and
recommendation cards (### blocks under Key Findings and Recommendations), and
the bibliography (entries "[N] ..." become <li id="ref-N">).
"""
import html
import re
import sys
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent.parent / "references" / "html-templates.md"
BIB = re.compile(r"^(bibliography|references|works cited|sources)\s*$", re.I)
FINDINGS = re.compile(r"\b(key findings|findings|results)\b", re.I)
RECS = re.compile(r"\b(recommendations|implications|next steps)\b", re.I)
GRADES = {"high": "grade-high", "moderate": "grade-moderate", "low": "grade-low", "very low": "grade-vlow"}
PRIOS = {"critical": "prio-critical", "high": "prio-high", "moderate": "prio-moderate"}


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


def frontmatter(text):
    meta = {}
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            for line in text[4:end].splitlines():
                m = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
                if m:
                    meta[m.group(1).lower()] = m.group(2).strip().strip("\"'")
            text = text[end + 4:].lstrip("\n")
    return meta, text


def safe_href(url):
    """Return a link target safe for href, or None.

    Browsers drop control characters and spaces before reading a scheme, so do the same first,
    then allow only http(s), mailto, in-page anchors and relative paths.
    """
    url = re.sub(r"[\x00-\x20\x7f]", "", url)
    if re.match(r"(?i)(https?://|mailto:)", url):
        return url
    if re.match(r"[#/.?]|[A-Za-z0-9_~-]", url) and not re.match(r"[A-Za-z][A-Za-z0-9+.-]*:", url):
        return url
    return None


def inline(text, cite_links=True):
    codes = []

    def keep_code(m):
        codes.append("<code>" + html.escape(m.group(1)) + "</code>")
        return f"\x00{len(codes) - 1}\x00"

    text = re.sub(r"`([^`]+)`", keep_code, text)
    links = []

    def keep_link(m):
        label, url = m.group(1), safe_href(m.group(2))
        if url is None:
            links.append(inline(label, False))
            return f"\x01{len(links) - 1}\x01"
        ext = ' target="_blank" rel="noopener"' if re.match(r"https?:", url) else ""
        links.append(f'<a href="{html.escape(url, quote=True)}"{ext}>{inline(label, False)}</a>')
        return f"\x01{len(links) - 1}\x01"

    text = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", keep_link, text)
    text = html.escape(text, quote=False)
    text = re.sub(r"(?<![\"'=])\b(https?://[^\s<>()\"']+[^\s<>().,;:\"'])",
                  lambda u: f'<a href="{html.escape(u.group(1), quote=True)}" target="_blank" rel="noopener">{u.group(1)}</a>',
                  text)
    text = re.sub(r"\*\*(.+?)\*\*|__(.+?)__", lambda m: f"<strong>{m.group(1) or m.group(2)}</strong>", text)
    text = re.sub(r"(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?!\*)|(?<!\w)_(?!\s)(.+?)(?<!\s)_(?!\w)",
                  lambda m: f"<em>{m.group(1) or m.group(2)}</em>", text)
    if cite_links:
        def cite(m):
            first = re.match(r"\d+", m.group(1)).group(0)
            if int(first) > 999:  # a year, not a citation
                return m.group(0)
            return f'<a class="cite" href="#ref-{first}">[{m.group(1)}]</a>'
        text = re.sub(r"\[(\d+(?:\s*[-,–]\s*\d+)*)\]", cite, text)
    text = re.sub(r"(<strong>Evidence:</strong>\s*)(Very low|High|Moderate|Low)\b",
                  lambda m: f'{m.group(1)}<span class="badge {GRADES[m.group(2).lower()]}">{m.group(2)}</span>', text)
    text = re.sub(r"(<strong>Priority:</strong>\s*)(Critical|High|Moderate)\b",
                  lambda m: f'{m.group(1)}<span class="badge {PRIOS[m.group(2).lower()]}">{m.group(2)}</span>', text)
    text = re.sub(r"\x01(\d+)\x01", lambda m: links[int(m.group(1))], text)
    return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)


def render_list(lines):
    """lines: list of (indent, ordered, text). Returns nested list HTML."""
    out, stack = [], []
    for indent, ordered, text in lines:
        while stack and indent < stack[-1][0]:
            out.append(f"</li></{stack.pop()[1]}>")
        if not stack or indent > stack[-1][0]:
            tag = "ol" if ordered else "ul"
            stack.append((indent, tag))
            out.append(f"<{tag}><li>{inline(text)}")
        else:
            out.append(f"</li><li>{inline(text)}")
    while stack:
        out.append(f"</li></{stack.pop()[1]}>")
    return "".join(out)


def blocks(md):
    """Convert section Markdown to a list of (kind, html) blocks."""
    lines, out, i = md.splitlines(), [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append(("p", "<pre><code>" + html.escape("\n".join(lines[i + 1:j])) + "</code></pre>"))
            i = j + 1
        elif m := re.match(r"^(#{3,6})\s+(.*)$", line):
            level = min(len(m.group(1)), 4)
            out.append((f"h{level}", f"<h{level}>{inline(m.group(2))}</h{level}>"))
            i += 1
        elif re.match(r"^\s*([-*_])(\s*\1){2,}\s*$", line):
            out.append(("p", "<hr>"))
            i += 1
        elif line.lstrip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|?[\s:|-]+\|[\s:|-]*$", lines[i + 1]):
            cells = lambda row: [c.strip() for c in row.strip().strip("|").split("|")]
            head = "".join(f"<th>{inline(c)}</th>" for c in cells(line))
            j, rows = i + 2, []
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells(lines[j])) + "</tr>")
                j += 1
            out.append(("p", f'<div class="table-wrap"><table><thead><tr>{head}</tr></thead><tbody>{"".join(rows)}</tbody></table></div>'))
            i = j
        elif line.startswith(">"):
            j, quote = i, []
            while j < len(lines) and lines[j].startswith(">"):
                quote.append(lines[j][1:].strip())
                j += 1
            out.append(("p", "<blockquote>" + "".join(h for _, h in blocks("\n".join(quote))) + "</blockquote>"))
            i = j
        elif re.match(r"^\s*([-*+]|\d+[.)])\s+", line):
            j, items = i, []
            while j < len(lines):
                m = re.match(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$", lines[j])
                if m:
                    items.append((len(m.group(1).expandtabs(4)), m.group(2)[0].isdigit(), m.group(3)))
                elif lines[j].strip() and lines[j].startswith((" ", "\t")) and items:
                    ind, ordered, text = items[-1]
                    items[-1] = (ind, ordered, text + " " + lines[j].strip())
                else:
                    break
                j += 1
            out.append(("p", render_list(items)))
            i = j
        else:
            j, para = i, []
            while j < len(lines) and lines[j].strip() and not re.match(
                    r"^(#{1,6}\s|```|>|\s*([-*+]|\d+[.)])\s+|\s*\|)", lines[j]):
                para.append(lines[j].strip())
                j += 1
                if re.match(r"^\*\*(Evidence|Priority):\*\*", para[0]):
                    break  # a meta line is its own paragraph
            if not para:  # a line no other rule took; emit it as text
                para, j = [line.strip()], i + 1
            text = inline(" ".join(para))
            cls = ' class="finding-meta"' if re.match(r"<strong>(Evidence|Priority):", text) else ""
            out.append(("p", f"<p{cls}>{text}</p>"))
            i = j
    return out


def cards(bl, cls):
    """Wrap each ### block and what follows it in <article class=cls>."""
    out, open_ = [], False
    for kind, h in bl:
        if kind == "h3":
            if open_:
                out.append("</article>")
            open_ = not re.search(r">\s*open questions\s*<", h, re.I)
            out.append(f'<article class="{cls}">{h}' if open_ else h)
        else:
            out.append(h)
    if open_:
        out.append("</article>")
    return "\n".join(out)


def bibliography(md):
    entries, current = [], None
    for line in md.splitlines():
        m = re.match(r"^\s*(?:[-*]\s*)?\[?(\d+)[\].]\s+(.*)$", line)
        if m:
            current = [m.group(1), m.group(2)]
            entries.append(current)
        elif line.strip() and current:
            current[1] += " " + line.strip()
    if not entries:
        return "\n".join(h for _, h in blocks(md))
    items = "\n".join(f'<li id="ref-{n}"><span class="ref-n">[{n}]</span> {inline(t, False)}</li>'
                      for n, t in entries)
    return f'<ol class="refs">\n{items}\n</ol>'


def sections(body):
    title, parts, cur = None, [], None
    for line in body.splitlines():
        if m := re.match(r"^#\s+(.*)$", line):
            title = title or m.group(1).strip()
            continue
        if m := re.match(r"^##\s+(.*)$", line):
            cur = [m.group(1).strip(), []]
            parts.append(cur)
        elif cur is not None:
            cur[1].append(line)
        elif line.strip():
            cur = ["Overview", [line]]
            parts.append(cur)
    out, seen = [], set()
    for heading, lines in parts:
        md = "\n".join(lines)
        if BIB.match(heading):
            content = bibliography(md)
        elif FINDINGS.search(heading):
            content = cards(blocks(md), "finding")
        elif RECS.search(heading):
            content = cards(blocks(md), "rec")
        else:
            content = "\n".join(h for _, h in blocks(md))
        slug = slugify(heading)
        while slug in seen:
            slug += "-2"
        seen.add(slug)
        out.append((heading, slug, content))
    return title, out


def template(name):
    src = TEMPLATES.read_text(encoding="utf-8")
    key = "{SLIDES}" if name == "deck" else "{TOC_ITEMS}"
    for block in re.findall(r"```html\n(.*?)```", src, re.S):
        if key in block:
            return block
    sys.exit(f"template with {key} not found in {TEMPLATES}")


def evidence_summary(meta, secs):
    raw = meta.get("evidence", "")
    pairs = re.findall(r"(high|moderate|very_low|low)\s*:\s*(\d+)", raw, re.I)
    if not pairs:
        found = re.findall(r'class="badge (grade-\w+)"', "".join(c for _, _, c in secs))
        names = {"grade-high": "high", "grade-moderate": "moderate", "grade-low": "low", "grade-vlow": "very_low"}
        pairs = [(names[k], str(found.count(k))) for k in names if found.count(k)]
    label = lambda k: k.replace("_", " ").capitalize()
    return " &middot; ".join(f"{label(k)} {v}" for k, v in pairs if v != "0")


def main(argv):
    args, deck, public, out = [], "--deck" in argv, "--public" in argv, None
    it = iter(argv[1:])
    for a in it:
        if a == "-o":
            out = next(it, None)
        elif not a.startswith("--"):
            args.append(a)
    if len(args) != 1 or not Path(args[0]).is_file():
        print(__doc__.strip().splitlines()[2])
        return 2
    src = Path(args[0])
    meta, body = frontmatter(src.read_text(encoding="utf-8"))
    h1, secs = sections(body)
    title = html.escape(meta.get("title") or h1 or src.stem.replace("-", " "))
    page = template("deck" if deck else "doc")
    if public:
        page = re.sub(r"\s*<!-- Keep for private reports.*?-->", "", page)
        page = re.sub(r'\s*<meta name="robots"[^>]*>', "", page)

    if deck:
        total = len(secs)
        slides = "\n".join(
            f'<section class="slide" id="{slug}">\n  <div class="slide-num">Section {n:02d} of {total:02d}</div>\n'
            f"  <h2>{inline(heading, False)}</h2>\n{content}\n</section>"
            for n, (heading, slug, content) in enumerate(secs, 1))
        chips = "\n".join(
            f'<button class="idx-chip" onclick="goTo({n})">{html.escape(" ".join(heading.split()[:3]))}</button>'
            for n, (heading, _, _) in enumerate(secs))
        page = page.replace("{SLIDES}", slides).replace("{NAV_CHIPS}", chips)
    else:
        meta_bits = [html.escape(meta[k]) for k in ("date",) if meta.get(k)]
        if meta.get("sources"):
            meta_bits.append(f"{html.escape(meta['sources'])} sources")
        ev = evidence_summary(meta, secs)
        if ev:
            meta_bits.append(f"Findings by evidence grade: {ev}")
        meta_html = f'<p class="meta">{" &middot; ".join(meta_bits)}</p>' if meta_bits else ""
        page = re.sub(r'<p class="meta">.*?</p>', lambda _: meta_html, page, count=1)
        toc = "\n".join(f'      <li><a href="#{slug}">{inline(h, False)}</a></li>' for h, slug, _ in secs)
        body_html = "\n".join(f'<section id="{slug}">\n  <h2>{inline(h, False)}</h2>\n{c}\n</section>'
                              for h, slug, c in secs)
        page = page.replace("{TOC_ITEMS}", toc).replace("{SECTIONS}", body_html)
    page = page.replace("{TITLE}", title)

    dest = Path(out) if out else src.with_suffix(".html")
    dest.write_text(page, encoding="utf-8")
    print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
