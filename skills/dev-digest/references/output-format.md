# Digest output format

Render from the bibliography file, not from memory: every title, URL, date and
number in the digest comes from `entries`. `[N]` always equals `ref_number`.

## Contents

- Markdown digest (default)
- Writing rules
- HTML digest (optional)

## Markdown digest (default)

File: `<output_dir>/YYYY-MM-DD.md` (add `-HHMM` if that file already exists).

```markdown
# Dev Digest: 2026-11-19

Window: 2026-11-12 07:00 to 2026-11-19 07:00 EST (7 days) · Sources: community HN only, web ok, academic fallback (OpenAlex)

## TL;DR

- **Wasmtime 30 ships component-model GC** and drops the old plugin ABI; worth testing before the runtime decision. [2]
- **Run-length encoded sequence CRDTs** cut memory 10x in a new preprint with a reference implementation. [1]
- ...

## WebAssembly runtimes

### [Release notes: Wasmtime 30](https://example.org/wasmtime-30) [2]
*blog, official · 2026-11-18 · also on HN (420 points, 180 comments)*

Two-sentence excerpt in your own words, from the item itself.

> Why it matters: this repo pins 28; 30 changes the plugin ABI.

### [Next item title](https://...) [3]
*reddit · 2026-11-17 · 90 upvotes, 20 comments*

Excerpt.

*12 more items not shown.*

## Local-first software and CRDTs

...

## Bibliography

1. A. Author (2026). "Faster sequence CRDTs via run-length encoding." *arXiv*. https://doi.org/10.48550/arXiv.2611.01234
2. Bytecode Alliance. "Release notes: Wasmtime 30." *Blog*, 2026-11-18. https://example.org/wasmtime-30
3. u/someone. "Thread title." *Reddit*, 2026-11-17. https://... (90 upvotes, 20 comments)

---
Sources: community HN only (Reddit/X searches empty) · web ok · academic fallback (OpenAlex)
Candidates 64 · merged 9 · already reported 7 · out of window 11 · off topic 5 · not shown 21
Generated 2026-11-19 12:05 by dev-digest
```

Section order: header, TL;DR, one section per topic in `topic_order`, bibliography,
footer. Omit a topic with no items and list it in the footer as "no new items".
Convert the window's UTC `start` and `end` to local time and show the timezone
abbreviation. Mark approximate dates (`date_approx`) with a leading `~`.

Bibliography entry forms:

- Web: `N. Author. "Title." *Platform*, YYYY-MM-DD. URL (engagement)`
- Academic: `N. Authors (Year). "Title." *Journal or server*. DOI link or URL`

When a web item has no visible author or account, use the site or project name
(for example "Bytecode Alliance" or "Hacker News"), never "Unknown".

## Writing rules

- TL;DR: exactly the items in `tldr_refs` (up to 5, only strong topic matches).
  If it holds two, write two bullets; if empty, omit the section. Never pad with
  weaker items. Each bullet is one sentence: the finding in bold, then why it
  matters (to the topic's `why` line or a context note).
- Excerpts describe what the item says. Do not speculate past it.
- "Why it matters" lines appear only when the entry has a `context_note`.
- Engagement is shown exactly as reported. Never estimate numbers.
- No em dashes; use commas, colons or parentheses.
- Keep the whole digest scannable in about three minutes: tight excerpts, no
  preamble, no closing summary.

## HTML digest (optional, `format: html` or `both`)

File: `<output_dir>/YYYY-MM-DD.html`. Same content and order as the Markdown.

Requirements:

- One self-contained file: inline `<style>`, no external CSS, fonts, CDN or
  JavaScript. It must open from disk and survive being emailed.
- `<meta name="viewport" content="width=device-width, initial-scale=1">` and
  `<meta name="robots" content="noindex, nofollow">`.
- All colors as CSS custom properties on `:root`, with a dark variant under
  `@media (prefers-color-scheme: dark)`. Assign each topic an accent token
  (`--topic-1`, `--topic-2`, ...) used for its heading rule and TL;DR dot.
- Platform badges: small uppercase labels. Brand colors may be inline since they
  are external standards (Reddit `#ff4500`, HN `#ff6600`, X `#1d9bf0`,
  YouTube `#ff0000`, LinkedIn `#0a66c2`); everything else uses a muted token.
- Citations as `<sup><a href="#ref-N">[N]</a></sup>`; bibliography items carry
  `id="ref-N"`.
- Collapse long topic sections with native `<details><summary>`.
- Readable at 400px: max content width about 800px, single column, wrapping rows.

Minimal skeleton:

```html
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="robots" content="noindex, nofollow">
  <title>Dev Digest: YYYY-MM-DD</title>
  <style>
    :root { --bg:#fff; --fg:#111827; --muted:#6b7280; --border:#e5e7eb;
            --topic-1:#2563eb; --topic-2:#7c3aed; --topic-3:#059669; }
    @media (prefers-color-scheme: dark) {
      :root { --bg:#0f172a; --fg:#f1f5f9; --muted:#94a3b8; --border:#334155; }
    }
    body { background:var(--bg); color:var(--fg); font:16px/1.5 system-ui, sans-serif; margin:0; }
    main { max-width:800px; margin:0 auto; padding:24px 16px; }
    .meta, .why { color:var(--muted); font-size:.85rem; }
    .why { font-style:italic; border-left:2px solid var(--border); padding-left:8px; }
    .badge { font-size:.7rem; font-weight:600; text-transform:uppercase; padding:2px 6px;
             border-radius:4px; color:#fff; background:var(--muted); }
  </style>
</head>
<body><main>
  <header>...</header>
  <section class="tldr">...</section>
  <section class="topic">...</section>
  <section class="bibliography"><ol>...</ol></section>
  <footer>...</footer>
</main></body>
</html>
```
