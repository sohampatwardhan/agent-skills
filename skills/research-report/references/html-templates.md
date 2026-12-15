# HTML Templates

Read only for `format: html` or `format: deck`. Both templates are
self-contained: inline CSS and JS, system fonts, no network requests. Both
follow light and dark mode and print cleanly.

Normally you do not fill these by hand: `scripts/md_to_html.py` reads them from
this file and renders the report Markdown into them (`--deck` for slides,
`--public` to drop noindex). Fill by hand only when Python is unavailable,
following the rules below. `check_report.py` fails on any `{placeholder}` left
behind.

## Contents

1. Markdown-to-HTML conversion rules
2. Document template (`format: html`)
3. Deck template (`format: deck`)

## 1. Conversion rules

- `<h2>` for section titles, `<h3>` and `<h4>` below them. One `<h1>` per page
  (document only).
- `<p>` for prose, `<ul>`/`<ol>` for lists, `<blockquote>` for quotes.
- Tables: `<div class="table-wrap"><table><thead>...</thead><tbody>...</tbody></table></div>`.
- `<strong>` for bold, `<em>` for emphasis.
- In-text citation: `<a class="cite" href="#ref-3">[3]</a>`.
- Bibliography: `<ol class="refs">` with one `<li id="ref-N">` per source,
  starting with `<span class="ref-n">[N]</span>`. The title is the link:
  to `https://doi.org/<doi>` when a DOI exists, else to the stable URL
  followed by `(no DOI)`. No trailing bare URLs. External links get
  `target="_blank" rel="noopener"`.
- Evidence grade: `<span class="badge grade-high">High</span>` (also
  `grade-moderate`, `grade-low`, `grade-vlow`).
- Priority: `<span class="badge prio-critical">Critical</span>` (also
  `prio-high`, `prio-moderate`).
- Key finding: `<article class="finding">` with an `<h3>` headline, a
  `<p class="finding-meta">` holding the grade badge and citations, then
  detail. Long supporting detail goes in `<details><summary>`.
- Recommendation: `<article class="rec">` with an `<h3>` action headline and a
  `<p class="finding-meta">` holding priority, grade, and citations.
- No inline `style=` attributes. Escape `&`, `<`, `>` in text.
- No `<html>`, `<head>`, or `<body>` tags inside section content.

## 2. Document template

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<!-- Keep for private reports. Remove only after the user confirms the report is public. -->
<meta name="robots" content="noindex, nofollow">
<title>{TITLE}</title>
<style>
  :root {
    --bg: #fbfaf7; --surface: #ffffff; --ink: #1d2433; --muted: #4b5563;
    --line: #e5e1d8; --accent: #2f6f8f; --accent-soft: #e6f0f4;
    --high: #1f7a4d; --moderate: #8a6100; --low: #b4532a; --vlow: #9b2f2f;
    color-scheme: light;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #14171c; --surface: #1c2027; --ink: #e7e9ee; --muted: #a6adbb;
      --line: #2c323c; --accent: #7fb8d4; --accent-soft: #1f2c35;
      --high: #5fc48f; --moderate: #e0b54a; --low: #e88a5f; --vlow: #e37474;
      color-scheme: dark;
    }
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--bg); color: var(--ink);
    font: 17px/1.7 system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
  main { max-width: 46rem; margin: 0 auto; padding: 3rem 1.25rem 5rem; }
  .eyebrow { margin: 0; font-size: .8rem; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; color: var(--accent); }
  h1 { font-size: clamp(1.9rem, 4vw, 2.6rem); line-height: 1.15; margin: .4rem 0 .6rem; }
  .meta { color: var(--muted); font-size: .95rem; margin: 0 0 2rem; }
  h2 { font-size: 1.6rem; line-height: 1.25; margin: 3rem 0 1rem; padding-top: 1rem; border-top: 1px solid var(--line); }
  h3 { font-size: 1.2rem; margin: 1.8rem 0 .5rem; }
  h4 { font-size: 1rem; margin: 1.2rem 0 .4rem; color: var(--accent); }
  p, li { color: var(--ink); }
  a { color: var(--accent); text-underline-offset: 2px; }
  a.cite { text-decoration: none; font-size: .85em; vertical-align: super; line-height: 0; }
  nav.toc { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 1rem 1.25rem; }
  nav.toc h2 { border: 0; margin: 0 0 .4rem; padding: 0; font-size: 1rem; }
  nav.toc ol { margin: 0; padding-left: 1.2rem; }
  blockquote { margin: 1.2rem 0; padding: .9rem 1.2rem; background: var(--accent-soft); border-left: 4px solid var(--accent); border-radius: 0 10px 10px 0; }
  .table-wrap { overflow-x: auto; margin: 1.2rem 0; }
  table { width: 100%; border-collapse: collapse; font-size: .95rem; }
  th, td { text-align: left; padding: .6rem .75rem; border-bottom: 1px solid var(--line); vertical-align: top; }
  th { font-size: .8rem; text-transform: uppercase; letter-spacing: .04em; color: var(--muted); }
  .finding, .rec { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 1rem 1.25rem; margin: 1rem 0; }
  .finding h3, .rec h3 { margin-top: 0; }
  .finding-meta { font-size: .9rem; color: var(--muted); margin: -.2rem 0 .6rem; }
  .badge { display: inline-block; padding: .1rem .55rem; border-radius: 6px; border: 1px solid currentColor;
    font-size: .75rem; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; }
  .grade-high { color: var(--high); } .grade-moderate { color: var(--moderate); }
  .grade-low { color: var(--low); } .grade-vlow { color: var(--vlow); }
  .prio-critical { color: var(--vlow); } .prio-high { color: var(--low); } .prio-moderate { color: var(--moderate); }
  details summary { cursor: pointer; font-weight: 600; color: var(--accent); }
  ol.refs { list-style: none; padding: 0; font-size: .95rem; }
  ol.refs li { margin: 0 0 .8rem; padding-left: 2.6rem; text-indent: -2.6rem; }
  .ref-n { display: inline-block; width: 2.6rem; text-indent: 0; color: var(--muted); }
  ol.refs li:target { background: var(--accent-soft); border-radius: 6px; }
  @media print {
    body { background: #fff; color: #000; font-size: 11pt; }
    main { max-width: none; padding: 0; }
    nav.toc { display: none; }
    .finding, .rec, blockquote, table { break-inside: avoid; }
    h2, h3 { break-after: avoid; }
    details > *:not(summary) { display: block; }
  }
</style>
</head>
<body>
<main>
  <header>
    <p class="eyebrow">Research report</p>
    <h1>{TITLE}</h1>
    <p class="meta">{DATE} &middot; {SOURCE_COUNT} sources &middot; Evidence: {EVIDENCE_SUMMARY}</p>
  </header>
  <nav class="toc" aria-label="Contents">
    <h2>Contents</h2>
    <ol>
{TOC_ITEMS}
    </ol>
  </nav>
{SECTIONS}
</main>
</body>
</html>
```

TOC item: `<li><a href="#{slug}">{Heading}</a></li>`

Section:

```html
<section id="{slug}">
  <h2>{Heading}</h2>
  {section HTML}
</section>
```

## 3. Deck template

One section per full-viewport slide, a chip bar for navigation, arrow keys,
Home/End, and `#slide-N` deep links. Promote `###` subsections to their own
slides when a section would scroll more than about two screens.

```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<!-- Keep for private reports. Remove only after the user confirms the report is public. -->
<meta name="robots" content="noindex, nofollow">
<title>{TITLE}</title>
<style>
  :root {
    --bg: #f7f6f2; --surface: #ffffff; --ink: #1d2433; --muted: #4b5563;
    --line: #e2ded4; --accent: #2f6f8f; --accent-soft: #e6f0f4; --bar: #1d2433; --bar-ink: #c9ced8;
    --high: #1f7a4d; --moderate: #8a6100; --low: #b4532a; --vlow: #9b2f2f;
    color-scheme: light;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #14171c; --surface: #1c2027; --ink: #e7e9ee; --muted: #a6adbb;
      --line: #2c323c; --accent: #7fb8d4; --accent-soft: #1f2c35; --bar: #0d0f13; --bar-ink: #a6adbb;
      --high: #5fc48f; --moderate: #e0b54a; --low: #e88a5f; --vlow: #e37474;
      color-scheme: dark;
    }
  }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { height: 100%; overflow: hidden; }
  body { background: var(--bg); color: var(--ink);
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif; }
  .slide { height: calc(100vh - 52px); overflow-y: auto; padding: 56px 80px 48px; display: none; flex-direction: column; }
  .slide.active { display: flex; }
  @media (max-width: 800px) { .slide { padding: 28px 20px 40px; } }
  .slide-num { font-size: 12px; font-weight: 700; color: var(--accent); text-transform: uppercase; letter-spacing: .1em; margin-bottom: 12px; }
  .slide h2 { font-size: clamp(26px, 4vw, 36px); font-weight: 800; line-height: 1.15; margin-bottom: 20px; max-width: 820px; }
  .slide h3 { font-size: 21px; font-weight: 700; margin: 22px 0 10px; }
  .slide h4 { font-size: 16px; font-weight: 700; color: var(--accent); margin: 16px 0 8px; }
  .slide p { font-size: 16px; line-height: 1.75; margin-bottom: 14px; color: var(--muted); max-width: 760px; }
  .slide ul, .slide ol { margin: 10px 0 16px 24px; font-size: 16px; line-height: 1.7; color: var(--muted); max-width: 760px; }
  .slide li { margin-bottom: 8px; }
  .slide strong { color: var(--ink); }
  .slide blockquote { background: var(--accent-soft); border-left: 4px solid var(--accent); padding: 16px 22px; border-radius: 0 12px 12px 0; margin: 16px 0; max-width: 760px; }
  .slide a { color: var(--accent); font-weight: 600; text-underline-offset: 2px; }
  a.cite { text-decoration: none; font-size: .85em; vertical-align: super; line-height: 0; }
  .table-wrap { overflow-x: auto; max-width: 820px; margin: 16px 0; }
  .slide table { width: 100%; border-collapse: collapse; }
  .slide th { background: var(--bar); color: #fff; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; padding: 12px 14px; text-align: left; }
  .slide td { background: var(--surface); padding: 12px 14px; font-size: 14px; color: var(--muted); border-bottom: 1px solid var(--line); vertical-align: top; }
  .badge { display: inline-block; padding: 3px 10px; border-radius: 6px; border: 1px solid currentColor; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .04em; }
  .grade-high { color: var(--high); } .grade-moderate { color: var(--moderate); }
  .grade-low { color: var(--low); } .grade-vlow { color: var(--vlow); }
  .prio-critical { color: var(--vlow); } .prio-high { color: var(--low); } .prio-moderate { color: var(--moderate); }
  .finding, .rec { background: var(--surface); border: 1px solid var(--line); border-radius: 12px; padding: 18px 22px; margin: 14px 0; max-width: 820px; }
  .finding h3, .rec h3 { margin-top: 0; }
  .finding-meta { font-size: 14px; color: var(--muted); margin-bottom: 8px; }
  details { margin: 12px 0; max-width: 760px; }
  details summary { cursor: pointer; font-weight: 600; color: var(--accent); padding: 6px 0; }
  ol.refs { list-style: none; margin-left: 0; }
  .ref-n { color: var(--muted); margin-right: 6px; }
  .index-bar { position: fixed; bottom: 0; left: 0; right: 0; height: 52px; background: var(--bar); display: flex; align-items: center; gap: 6px; padding: 0 16px; overflow-x: auto; z-index: 10; }
  .idx-chip { padding: 6px 14px; border-radius: 20px; font: 600 12px/1 inherit; color: var(--bar-ink); background: transparent; border: 0; cursor: pointer; white-space: nowrap; }
  .idx-chip:hover, .idx-chip:focus-visible { color: #fff; outline: 1px solid var(--bar-ink); }
  .idx-chip.active { background: var(--accent); color: #fff; }
  .idx-progress { position: fixed; bottom: 52px; left: 0; height: 3px; background: var(--accent); transition: width .3s; z-index: 11; }
  .idx-arrows { margin-left: auto; display: flex; gap: 8px; }
  .idx-arrow { width: 32px; height: 32px; border-radius: 50%; border: 0; background: rgba(255,255,255,.12); color: #fff; font-size: 16px; cursor: pointer; }
  .idx-arrow:hover { background: var(--accent); }
  @media print {
    html, body { height: auto; overflow: visible; }
    .slide { display: flex; height: auto; break-after: page; }
    .index-bar, .idx-progress { display: none; }
  }
</style>
</head>
<body>
<div class="idx-progress" id="progress"></div>
<div class="deck" id="deck">
{SLIDES}
</div>
<nav class="index-bar" aria-label="Slides">
{NAV_CHIPS}
  <div class="idx-arrows">
    <button class="idx-arrow" onclick="prev()" aria-label="Previous slide">&larr;</button>
    <button class="idx-arrow" onclick="next()" aria-label="Next slide">&rarr;</button>
  </div>
</nav>
<script>
  const slides = document.querySelectorAll('.slide');
  const chips = document.querySelectorAll('.idx-chip');
  const progress = document.getElementById('progress');
  let current = 0;
  function goTo(i) {
    if (i < 0 || i >= slides.length) return;
    slides[current].classList.remove('active');
    if (chips[current]) chips[current].classList.remove('active');
    current = i;
    slides[current].classList.add('active');
    if (chips[current]) { chips[current].classList.add('active'); chips[current].scrollIntoView({ inline: 'nearest', block: 'nearest' }); }
    progress.style.width = ((current + 1) / slides.length * 100) + '%';
    history.replaceState(null, '', '#slide-' + (current + 1));
  }
  function next() { goTo(current + 1); }
  function prev() { goTo(current - 1); }
  document.addEventListener('keydown', e => {
    if (e.target.closest('input, textarea, select')) return;
    if (e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' ') { e.preventDefault(); next(); }
    if (e.key === 'ArrowLeft' || e.key === 'PageUp') { e.preventDefault(); prev(); }
    if (e.key === 'Home') { e.preventDefault(); goTo(0); }
    if (e.key === 'End') { e.preventDefault(); goTo(slides.length - 1); }
  });
  document.addEventListener('click', e => {
    const a = e.target.closest('a.cite');
    if (!a) return;
    const ref = document.querySelector(a.getAttribute('href'));
    const slide = ref && ref.closest('.slide');
    if (slide) { e.preventDefault(); goTo([...slides].indexOf(slide)); ref.scrollIntoView({ block: 'center' }); }
  });
  const m = location.hash.match(/^#slide-(\d+)$/);
  slides[0].classList.add('active');
  if (chips[0]) chips[0].classList.add('active');
  progress.style.width = (1 / slides.length * 100) + '%';
  if (m) goTo(Number(m[1]) - 1);
</script>
</body>
</html>
```

Slide:

```html
<section class="slide" id="{slug}">
  <div class="slide-num">Section {NN} of {TOTAL}</div>
  <h2>{Section Heading}</h2>
  {section HTML}
</section>
```

Nav chip (one per slide, same order): `<button class="idx-chip" onclick="goTo({index})">{Short Label}</button>`
where `{index}` is zero-based and `{Short Label}` is 1 to 3 words.
