---
name: research-report
description: >
  Use when research material (a literature review, findings file, notes, a
  Zotero synthesis note, wiki pages, or any pile of sources) needs to become a
  structured, cited report, or when a finished report needs to be exported or
  published. Triggers: "write up the research", "compose a report", "turn this
  lit review into a report", "make a briefing", "executive summary of these
  findings", "render as HTML", "make report slides", "report to PDF", "publish
  this report", "deploy the report", "share the report via URL", "add it to the
  reports index", or right after a deep-research or research-wiki session.
  Keywords: research report, literature review, evidence synthesis, briefing,
  citations, bibliography, DOI, evidence grading, executive summary,
  recommendations, self-contained HTML, slide deck, noindex, GitHub Pages,
  Vercel, static site.
license: MIT
metadata:
  version: "1.0.0"
---

# Research Report

Turn research material into a report a non-specialist can act on, then
optionally export or publish it.

**Core principle:** the reader gets the answer before the evidence, and every
claim traces to a source they can check. Composing and publishing are separate
steps. Local is the default; nothing leaves the machine until the user
confirms it.

Pairs with, but never requires:
- `deep-research`: academic search, CrossRef-verified citations, Zotero
  synthesis notes. Honor its `verify_state` and `abstract|fulltext` markers.
- `research-wiki`: topic pages as input; offer to file the finished report's
  key findings back to it.
- `make-pdf`: Markdown to PDF export.

Any input works: Markdown, plain text, JSON findings, CSV, PDFs, web clippings,
a pasted chat summary.

## Configuration

Paths are relative to the project root (the git root, else the current
directory). Resolve each value in this order: what the user says in this
request, then `.research-report.json` at the project root if it exists, then
the default. Never hardcode home-directory paths. Never write the config file
unless the user asks.

| Key | Default | Meaning |
|---|---|---|
| `reports_dir` | `reports/` | Where composed reports are written |
| `sources` | ask, else scan `research/`, `notes/`, `reports/` | Input files or folders |
| `format` | `md` | `md`, `html` (long-form document), `deck` (HTML slides), or a list such as `[md, html]` |
| `audience` | smart non-specialist | Who must understand it |
| `citation_style` | numbered `[1]` | Or `author-year` |
| `visibility` | `private` | `private` adds noindex; `public` only after the user says so |
| `publish_target` | `none` | `none`, `pdf`, `static-site`, or `runtime` |
| `site_repo` | unset | Local clone of the static site repo (static-site only) |
| `site_base_url` | unset | e.g. `https://<user>.github.io/<repo>` |
| `site_reports_path` | `reports/` | Folder inside `site_repo` for report files |
| `site_index` | `index.html` | Landing page inside `site_repo` listing reports |
| `local_index` | `<reports_dir>/index.md` | Markdown table of every report, newest first |

Example `.research-report.json`:

```json
{ "reports_dir": "docs/reports", "format": "html",
  "publish_target": "static-site", "site_repo": "../my-reports-site",
  "site_base_url": "https://example.github.io/my-reports-site" }
```

If the current directory holds no research sources and no config, ask where
reports should go instead of writing into an unrelated repo. If
`publish_target` is `static-site` and `site_repo` or `site_base_url` is unset,
ask. Never guess a remote.

## Compose workflow

Templates and detailed rules live in `references/`. Read
`references/composition.md` before writing. Read
`references/html-templates.md` only for `html` or `deck` output.

### 1. Gather inputs

- Use the paths given. If none, look for the newest likely source in the
  configured `sources` locations (`*lit-review*.md`, `*findings*`,
  `*synthesis*`, `*notes*`), show what you found, and confirm before using it.
- From a Zotero synthesis note (deep-research output): read it with whatever
  Zotero tool is available, or ask the user to export it to a file.
- Read every input in full. Parse YAML frontmatter (query, date, source counts,
  evidence distribution) separately from the body.
- Prefer synthesized material over raw search dumps. If the input is only raw
  records, say the report will be thinner and offer to run `deep-research`
  synthesis first.

### 2. Build the source ledger

Before writing prose, list every source with: short id, full reference, DOI or
URL, the claims it supports, the provenance (`fulltext`, `abstract`, or
`secondary`), and a quality note (design, size, risk of bias). Grades are
assigned per finding, not per source (`references/composition.md` §4).

- Sources marked `phantom` or unresolved: never cite. List them under "Not
  substantiated" if they mattered.
- `unverified` sources (no DOI): may appear in the bibliography; they support a
  claim only if independently confirmed.
- `abstract`-only support for a load-bearing claim: say so in the text.
- Never invent a DOI, page number, author, year, or quotation. A missing
  detail stays missing and is flagged.

### 3. Plan the structure

Split the input on `##` headings and classify each section by role (summary,
key findings, consensus and debate, evidence quality, comparison, gaps,
recommendations, bibliography; keyword table in the reference). Promote `###`
subsections to their own sections when a parent covers several distinct
comparison dimensions.

Two sections are always required. Compose them if the input lacks them, even
when similar content exists under another heading:

1. **Executive Summary** (first): 2 to 3 key messages that lead with the
   implication, then 3 to 4 question subheadings ("What did we find?", "How
   sure are we?") with numbers and narrative under each.
2. **Implications and Recommendations** (just before the bibliography): action
   verbs first ("Adopt X", "Avoid Y", "Test Z"), each with a priority
   (Critical / High / Moderate), the evidence behind it, and what remains
   uncertain. End with 2 to 3 open questions.

Default order: Executive Summary, Background (only if needed), Key Findings,
Consensus and Debate, Evidence Quality, Gaps and Limitations, Implications and
Recommendations, Bibliography, then Not Substantiated and Method if present.

### 4. Write

- Executive summary last in time, first in position: draft it after the body.
- Each key finding: one-sentence headline, evidence grade, citations, then the
  supporting detail.
- Follow the voice rules in the reference: define terms on first use, give the
  "so what" before methodology, name the literature instead of "studies show".
- Cite every factual claim. Bibliography lists every cited source, complete,
  never truncated, with each title linked to its DOI (or stable URL).
- Keep the author's structure for sections that need no special rendering.

### 5. Render

Pick one slug for all outputs: lowercase, hyphenated, date-prefixed
(`2026-03-14-topic-name`). Never overwrite an existing report without asking;
add `-v2` instead.

1. Always write the Markdown first: `<reports_dir>/<slug>.md`, following the
   skeleton in `references/composition.md` (frontmatter, `**Evidence:**` and
   `**Priority:**` lines, `[N]` bibliography entries). It is the source for
   every other format and for PDF export, so keep it.
2. For `html` and `deck`, convert it with the bundled script (Python 3,
   standard library only), which fills the templates in
   `references/html-templates.md`:

   ```bash
   python3 <skill-dir>/scripts/md_to_html.py <reports_dir>/<slug>.md                                  # -> <slug>.html
   python3 <skill-dir>/scripts/md_to_html.py <reports_dir>/<slug>.md --deck -o <reports_dir>/<slug>-deck.html
   ```

   Add `--public` only for a report the user confirmed is public (it drops
   noindex). If Python is unavailable, fill the template by hand using the
   conversion rules in that reference.
3. HTML rules: inline CSS and JS only, system fonts, no external requests, no
   inline `style=` attributes, no placeholders left behind. Private reports
   keep `<meta name="robots" content="noindex, nofollow">`.

### 6. Check

Run the bundled checker on every rendered file (`.md`, `.html`,
`-deck.html`):

```bash
python3 <skill-dir>/scripts/check_report.py <reports_dir>/<slug>.md
python3 <skill-dir>/scripts/check_report.py <reports_dir>/<slug>.html            # add --public for a public report
```

It flags leftover placeholders, citations with no bibliography entry,
bibliography entries never cited, malformed DOIs, external resource or CSS
`url()` loads, and a missing noindex tag on private HTML. Fix errors in the
Markdown, re-render, and re-run. If a browser
tool is available, open the HTML and confirm the first screen and navigation
render. Otherwise tell the user the file path to open.

### 7. Hand off

Report the file paths, section list, finding count by grade, and anything
flagged. Then offer the next step in one line: keep it local (done), export to
PDF, or publish. If a `research-wiki` is in use, offer to add the key findings
and a link to the report.

## Publish workflow (optional)

Run only when the user asks to export or publish. Details, index templates and
host notes: `references/publishing.md`.

Sandboxed runtimes often block network access by default (common in Codex).
`git pull`, `git push`, and the live-URL check then need network permission.
If a network step fails or is blocked, stop and tell the user what needs
approval; never treat a blocked push or check as success.

### 1. Choose the target

- `none`: the report stays in `reports_dir`. Nothing else to do.
- `pdf`: use the `make-pdf` skill on the Markdown version if it exists,
  otherwise print the HTML to PDF with whatever tool is available. Local only.
- `static-site`: copy into `site_repo`, update indexes, commit, push. The host
  (GitHub Pages, Vercel, Netlify, or similar) deploys on push.
- `runtime`: if the agent runtime has its own page-publishing tool, use it and
  follow that tool's rules. The privacy gate below still applies.

### 2. Privacy gate (static-site and runtime)

Scan the report for private data: personal details about identifiable people,
unpublished or confidential work, internal hostnames or URLs, credentials,
anything under NDA or the user marked sensitive. Show the user what you found
(or "nothing found"), the exact destination, and whether the site or repo is
publicly readable. **Publish only after an explicit yes in this conversation.**
Prior approval for another report does not carry over.

`noindex` keeps search engines out. It is not access control: anyone with the
URL can read the page, and a public repo exposes the source.

### 3. Static-site steps

1. Validate: the file exists, is HTML, and passes `check_report.py`.
2. Copy to `<site_repo>/<site_reports_path><slug>.html`.
3. Ensure noindex unless the user confirmed the report is public.
4. Add a card to the top of `site_index` (newest first) and a row to the top
   of `local_index`, using the templates in the reference. Escape `&`, `<`, `>`.
5. Run `git -C <site_repo> status`. Stage only the report and index files,
   never `git add -A`. Commit as `publish: <title>`, then push to the
   configured branch.
6. Commit the `local_index` change in its own repo only if the user wants
   that.

### 4. Verify the published URL

Do not report success until the live URL checks out. Poll for up to about 5
minutes (deploys take time):

- HTTP 200 after redirects for `<site_base_url>/<site_reports_path><slug>.html`
- the served page contains the report title
- the served page still has the noindex meta tag (private reports)
- the index page links to the new report

If it never returns 200, report the deploy as unconfirmed, give the commit
hash, and suggest checking the host's deploy log. Do not claim it is live.

### 5. Report back

Give the verified URL, the commit, which indexes changed, and the visibility.
Send notifications (chat, email) only if the user asks.

## Quick reference

| Situation | Do |
|---|---|
| No input path | Scan `sources` locations, confirm the newest match |
| Input lacks an executive summary or recommendations | Compose them; they are required |
| Source has no DOI | Cite by URL or catalog record; mark unverified |
| Claim only in an abstract | Say "(abstract only)" for load-bearing claims |
| Phantom or unresolved citation | Never cite; list under Not Substantiated |
| Need a PDF | `make-pdf` on the Markdown version |
| Want slides | `format: deck` |
| Want several formats | `format: [md, html]`; one slug, Markdown converted by `md_to_html.py` |
| Push or URL check blocked in a sandbox | Ask for network permission; never report success |
| Publishing anything | Privacy gate, explicit yes, then verify the live URL |
| Report is private | Keep noindex; remember noindex is not access control |
| Site has no index page | Offer to create one from the reference template |
| Deploy not live after polling | Report "unconfirmed" with the commit hash |

## Common mistakes

- **Methodology first.** Readers quit before the answer. Executive summary
  and implications lead.
- **Unsourced or invented details.** A plausible DOI or year that you did not
  read in a source is fabrication. Leave it out and flag it.
- **Grading by journal prestige.** Grade by study design, consistency,
  directness, and size, not by venue.
- **Truncated bibliography.** Include every cited source. Remove uncited ones
  or cite them.
- **"The literature suggests."** Name which studies and how many.
- **Treating noindex as privacy.** It only hides the page from search engines.
- **`git add -A` in the site repo.** It sweeps in unrelated files. Stage only
  what you changed.
- **Claiming "published" after the push.** Verify the live URL first.
- **Reusing old consent.** Each publish of private material needs its own yes.
- **External fonts or scripts in "self-contained" HTML.** They break offline
  and in sandboxed viewers. Use system fonts.
- **Hardcoded paths.** Use the config keys; the next project lives elsewhere.
- **Overwriting a previous report.** Version the slug instead.
