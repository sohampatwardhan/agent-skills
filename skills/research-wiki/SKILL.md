---
name: research-wiki
description: Use when the user wants to build, update, search or health-check a persistent research knowledge base of cross-referenced Markdown articles, e.g. "research wiki", "knowledge base", "LLM wiki", "Karpathy wiki", "kb compile", "compile the wiki", "query the wiki", "what does our research say about", "lint the wiki", "ingest these findings", "add this to the wiki", "file this research", "synthesize", "wiki graph"; after a deep-research or literature-search session whose findings should be kept; or when Markdown or JSON findings files, a pasted AI research report, or a Zotero research session need turning into topic, entity and concept articles with an index. Not for finding new sources or one-off web searches.
license: MIT
metadata:
  version: "1.0.0"
---

# Research Wiki

A research knowledge base the LLM writes and maintains, after Andrej Karpathy's
"LLM wiki" pattern. Research findings are compiled once into persistent,
cross-referenced Markdown articles with an index, instead of being re-derived
from raw sources on every question.

**Core principle:** raw findings are immutable; the wiki is compiled from them,
incrementally, with provenance on every page. The human curates sources and asks
questions; the LLM routes, writes, links and checks. Integrate new evidence into
existing pages. Never rewrite history, and never persist a synthesis that cannot
name the articles it came from.

Three layers:
1. **Raw findings** (`{FINDINGS}`): JSON or Markdown from any research tool. Never edited.
2. **Wiki** (`{WIKI_ROOT}`): topics, entities, concepts, synthesis pages, index. Owned by the LLM.
3. **Schema** (`{WIKI_ROOT}/SCHEMA.md`): conventions, co-evolved by human and LLM.

## Configuration

Paths resolve relative to the current project. Defaults:

| Name | Default |
|------|---------|
| `WIKI_ROOT` | `research/wiki/` |
| `FINDINGS` | `research/findings/` |

Override by naming paths in the request, a line in the project's agent
instructions file (e.g. `research-wiki: wiki=docs/kb findings=notes/findings`), or
the `RESEARCH_WIKI_ROOT` / `RESEARCH_FINDINGS` environment variables. Every other
file lives in `WIKI_ROOT`: `index.md`, `log.md`, `SCHEMA.md`,
`synthesis-queue.md`, `learnings.md`, `aliases.json`, `pending-aliases.json`,
`.compile-state.json`.

Helper script (Python 3, stdlib only), run from the project root; resolve
`scripts/` against this skill's directory:

```
python3 scripts/wiki_tools.py [--wiki DIR] [--findings DIR] init|manifest|state|lint|stats|index|graph
```

If Python is unavailable, do the same steps by hand; the script only automates
the mechanical parts.

References, loaded when needed:
- `references/wiki-schema.md`: article types, creation thresholds, frontmatter, body template, trust banners, coverage tags (copied to `SCHEMA.md` by `init`).
- `references/formats.md`: findings input shapes, normalization rules, state, aliases, log, queue and learnings formats.
- `references/ingest.md`: the ingest modes.

## Every subcommand: before and after

**Before:** read `learnings.md` (skip if absent). Apply known false positives,
routing conventions and calibrated thresholds.

**After:** print a **Connections Noticed** block (format in `formats.md`), then
update `synthesis-queue.md` and `learnings.md` under their rules. Queue an
entry only if a connection meets at least one surprise criterion:

1. Two articles share 5+ sources but neither links to the other and no synthesis page covers both.
2. A claim in one article contradicts a claim in a linked article.
3. A concept appears in 4+ topic articles but has no page, or only a stub.
4. A gap looks systematic (e.g. every benchmark paper in the wiki lacks a replication).
5. An author or group cluster spans domains in a way no raw source mentions.

A repeat sighting increments the entry's `Recurrence` instead of adding a new
entry. Promotion: at `Recurrence >= 4` with evidence from 2+ distinct sessions,
run `synthesize` for it automatically. At 3 with cross-session evidence, ask the
user first. Never promote on single-session recurrence.

## init

`python3 scripts/wiki_tools.py init` creates the folders and control files and
copies the schema. It never overwrites. Run it when `WIKI_ROOT` does not exist;
for `query` and `lint` on a missing wiki, tell the user to compile first instead.

## compile

```
compile [--full] [--session <slug>] [--reindex] [--dry-run]
```

**1. Prerequisites.** Read `.compile-state.json`, `aliases.json`,
`pending-aliases.json` and `SCHEMA.md`. An empty state means a first run.

**2. Manifest.** `python3 scripts/wiki_tools.py manifest [--full] [--session S]`
groups findings files into sessions, oldest first. A session key is the file
name without its part suffix, `YYYY-MM-DD-<slug>`. That key is used everywhere:
in state, `last_session` and `sessions`. Re-running a topic on a new date makes a
new session. `*-plan` files are skipped. Each session comes with a reason: new,
new file, modified, forced, or a stale `in_progress` entry older than 30 minutes
(a failed run). For `--dry-run`, print it and stop. For `--reindex` alone, skip
to step 4.

**3. Compile one session at a time.** One session is one unit of context; never
load several sessions' raw findings at once.

- **a. Mark** it started: `python3 scripts/wiki_tools.py state start <session>`. Do not hand-edit `.compile-state.json`.
- **b. Read** the session's files, merge them, and apply the normalization rules in `formats.md` (dedupe by DOI, drop phantom sources, tag unverified and abstract-only evidence, never cite AI narrative). If `synthesis` or `recommendations` are present, they set emphasis.
- **c. Find overlap.** From `index.md` and `entity_registry`, list the existing articles this session touches (typically 5-15) by matching claim concepts, source topics and named entities against titles, summaries, slugs and aliases. The index is rebuilt after every session (3h), so it includes pages created earlier in this run.
- **d. Read frontmatter only** of those articles: title, type, sources, counts, `last_session`, `related`. Full text waits until you know you will edit the page.
- **e. Route** each source and claim: canonical name via `aliases.json`, then `pending-aliases.json` (approved, reviewed, proposed, in that order). If the environment offers an external concept index (a knowledge-graph or semantic-search tool), it may be consulted first; if it fails mid-session, use aliases for the rest of that session rather than mixing the two, and record `routing` as `full`, `partial` or `aliases`. Route to an existing article on a match. Otherwise apply the creation thresholds in `SCHEMA.md` (3+ items sharing a theme makes a topic, 2+ mentions of a named thing makes an entity, 3+ papers across 2+ sessions makes a concept). Below threshold, mention inline. Check `slug in entity_registry` (a flat list of strings) before creating anything. Propose an alias in `pending-aliases.json` when a match is likely but not certain. A claim whose only support is unverified sources goes under Open Questions as "Unconfirmed", never under Key Findings.
- **f. Update existing articles.** Read full text now. Append into the right section: findings to Key Findings, disagreements to Consensus & Debate, dated events to Timeline, practical implications to Current State, gaps to Open Questions. Integrate; do not delete earlier content. When newer evidence replaces an older line (a newer benchmark version, a retraction, a corrected figure), strike the old line through and say which session superseded it (format in `SCHEMA.md`). Two sources that simply disagree go under Consensus & Debate instead. In frontmatter: bump `papers` and `claims`, set `last_session` and `compile_date`, append (never replace) `sources`, `compiled_from`, `sessions`. Leave `derivation_depth` alone. Recompute coverage tags, confidence and the trust banner. Add cross-references to new pages, in both directions. A page that only gains a cross-link keeps its `last_session`, `sessions`, `compile_date` and counts. Only new evidence bumps them.
- **g. Create new articles** from the body template in `SCHEMA.md`, filled with specific content from this session. Set `provenance`, `compiled_from`, `compile_date`, `sessions`, `derivation_depth` (0 for primary) and the trust banner, and link related pages both ways. **Gate:** a page with `provenance: derived` or `type: synthesis` must list at least one existing article in `derived_from`. If it cannot, do not write it; print an error and log the block. Synthesis pages follow the field rules in `SCHEMA.md`.
- **h. Mark complete and reindex:** `python3 scripts/wiki_tools.py state complete <session> --created <paths> --updated <paths> [--routing aliases|full|partial]`. This records the files and the articles touched, adds the created slugs to `entity_registry`, updates totals and `quality_metrics`, and appends the Recent Activity line. Then run `python3 scripts/wiki_tools.py index`, so the next session sees this one's pages.

**4. Index.** Already rebuilt after each session. For `--reindex`, run
`python3 scripts/wiki_tools.py index` alone. Without the script, edit rows in
place for touched pages, update the header counts, and add the Recent Activity
line by hand (format in `formats.md`).

**5. Log and report.** `state complete` printed the metrics (`concept_count`,
`orphan_count`, `cross_ref_density`, `avg_papers_per_article`); `stats` prints
them again on demand. Append a `compile` entry to `log.md`. Tell the user:
sessions compiled with source and claim counts; pages created and updated;
metric deltas against the previous compile; sources skipped or held; items
that could not be routed; topics worth a lint pass.

**Backfill (`--full`).** Seed `entity_registry` from `aliases.json` canonical
slugs, then compile every session oldest first, then reindex. If subagents are
available, sessions may be compiled by parallel workers, one session each, all
seeded with the same registry; run a final reindex and cross-reference pass
yourself afterwards to reconcile duplicates and missing links. Otherwise run
them sequentially.

## query

```
query <question>
```

1. Read `index.md` and pick at most 3 topic, 3 entity and 2 concept articles. If the question needs more, say what is left out.
2. Read those articles in full and answer, citing `(from: <article title> > <section>)` plus the underlying DOI or author-year. Flag answers that rest on `[coverage: low` sections, derived pages or unverified sources.
3. **File back** only if the answer contains synthesis no page already states. Create a page with `type: synthesis`, `provenance: derived`, `derived_from` = the articles you actually read, `derivation_depth` = 1 + the deepest source's depth, `compiled_from: []`, a derived trust banner, in `topics/` or `concepts/`. Set `papers`, `confidence`, `sessions` and `last_session` by the synthesis rules in `SCHEMA.md`. Add back-links, reindex, and add a Recent Activity line (`query`). If a reviewer subagent is available, have it check the page against its `derived_from` articles for unsupported statements; otherwise re-read them yourself before saving.
4. **Gate:** if `derived_from` cannot be confirmed (the articles do not exist, or the answer came from general knowledge rather than the pages read), do not save. Tell the user: "File-back blocked: sources could not be confirmed; the answer was not saved." Log it as `file-back | BLOCKED`.
5. Log `query | <question>` with `filed_back: true|false`. If the user rejects a filed page, delete it, its index row and its back-links.
6. When the wiki lacks detail, point to the raw findings in the article's Sources section and offer to read them and update the article.

## lint

```
lint [--fix] [--deep]
```

Run `python3 scripts/wiki_tools.py lint [--max-age-days N]`. It reports, in
priority order:
- high-risk drift multipliers: the top 10 most-linked primary pages with `confidence: low`. Report these first, since errors there spread.
- stubs: primary pages with `confidence: low` and 0 papers. Synthesis pages are left out of this check and the drift check.
- stale pages: a `compiled_from` findings file newer than `compile_date`. Only raw findings count, never other files touched in the same pass.
- missing source files, orphans and coverage gaps.
- stale evidence: a linked article carries a later session this page has not absorbed, or the newest evidence is older than `--max-age-days` (default 180).
- provenance problems: empty or missing `derived_from`, chains with no primary page, a synthesis `papers` count that does not match its sources.
- broken links, index drift and stale proposed aliases.

Then add the checks that need judgment:
- **Missing concepts:** canonical names or recurring terms mentioned in 3+ articles with no page.
- **Missing cross-references:** article pairs sharing 2+ concepts or 3+ sources that do not link.
- **Contradictions:** compare each article's Consensus & Debate and Key Findings only against its directly linked articles. Flag the same factual claim stated differently without a debate note. Do not attempt whole-wiki contradiction search.

Report as one Markdown lint report: summary counts, then a section per check.

**`--fix`** adds missing bidirectional cross-references, creates stub pages for
missing concepts (tagged `[coverage: low]`), and offers to fold stubs into their
parent topic: move the content, repoint every inbound link (`articles_touched` in
state narrows the search; confirm with a text search), delete the stub, drop it
from `entity_registry`, reindex, log. It never resolves contradictions or
staleness; those need the user or a recompile.

**`--deep`** reconciles pages with ground truth: for each page (or a named
subset) read the raw files in `compiled_from`, compare the page's key claims with
the source claims, and report specific drift ("page says X; source says Y"):
claims softened, strengthened, merged or lost during incremental compiles. It is
expensive; run it periodically. With subagents available, split pages across
reviewer workers and merge their reports.

## ingest

```
ingest --file <path>... | --adhoc | --paste | --zotero <tag|collection> | --crossref <dir> | --audit <list> [--no-enrich]
```

Turns an input into a findings file, compiles it, and reports. Modes, enrichment
and normalization are in `references/ingest.md`. Raw findings are written once and
never edited.

## synthesize

```
synthesize [<SC-id>...] [--all]
```

1. Read pending entries in `synthesis-queue.md`. By default process entries with `Recurrence >= 2`; `--all` processes every pending entry; ids select specific ones.
2. Group entries that involve the same articles.
3. For each group, read the involved articles in full and write one synthesis page (`type: synthesis`, `provenance: derived`, `derived_from` set, gate as in compile, field rules in `SCHEMA.md`), in `topics/` or `concepts/` by scope. Link it from the involved articles.
4. Mark the entries `synthesized`, reindex, add a Recent Activity line (`synthesize`), log, and report what was written and what remains pending.

## graph

`python3 scripts/wiki_tools.py graph [--out PATH]` writes a standalone HTML graph
(`{WIKI_ROOT}/viz.html` by default): nodes sized by source count and colored by
type, edges from `related:` and body links, filters by type and confidence, and
a detail panel on click. It loads D3 from a CDN, so viewing needs a network
connection.

## Pairing with a research skill

The wiki accepts findings from any source. A research skill such as
`deep-research`, if installed, is a natural feeder but not a requirement. Before new research on a topic, read
`index.md` and the relevant articles so the search starts from what is already
known. After a session, pull it in with `ingest --zotero <session tag>` or save
its findings to `{FINDINGS}` and run `compile`. When chaining automatically,
skip compiling sessions with fewer than 5 sources unless the user asks, and skip
silently if no wiki exists. Gaps found by `lint`, `--crossref` and `--audit` are
good queries for the next research session.

## Quick reference

| Command | Purpose | Writes |
|---------|---------|--------|
| `init` | Create the wiki skeleton | folders, control files |
| `compile` | Fold new findings into articles | articles, index, log, state |
| `compile --dry-run` | Show which sessions would compile | nothing |
| `compile --reindex` | Rebuild index from frontmatter | index |
| `query <q>` | Answer from the wiki, file back new synthesis | maybe a synthesis page, log |
| `lint` | Mechanical and judgment health checks | nothing |
| `lint --fix` | Add links, create or fold stubs | articles, index, log |
| `lint --deep` | Compare pages against raw findings | nothing |
| `ingest --<mode>` | Normalize an input, then compile | findings file, then as compile |
| `synthesize` | Drain the synthesis queue | synthesis pages, queue, index |
| `graph` | HTML graph of the wiki | `viz.html` |

## Common mistakes

| Mistake | Instead |
|---------|---------|
| Rewriting an article on update | Append and integrate; earlier evidence stays |
| Leaving an outdated line as if still current, or deleting it | Strike it through with the superseding session |
| Hand-editing `.compile-state.json` | `wiki_tools.py state start` / `state complete` |
| Keying sessions by bare slug | Use the dated key `YYYY-MM-DD-<slug>` everywhere |
| Reading full articles before routing | Index, then frontmatter, then full text only for pages you will edit |
| Compiling several sessions in one pass | One session per unit, state updated between them |
| Editing or overwriting a raw findings file | Raw findings are immutable; write a new file |
| Saving a synthesis without `derived_from` | Block it, say so, log it; never drop it silently |
| Citing a pasted AI report or a phantom DOI | Only resolved works are sources |
| Creating a page for every new term | Use the creation thresholds; mention inline below them |
| Treating `entity_registry` as a dict | It is a flat list of slug strings |
| Flagging staleness from non-findings files | Compare only `compiled_from` raw findings mtimes |
| Mixing external-index and alias routing in one session | Fall back to aliases for the rest of the session |
| Auto-fixing contradictions or staleness | Report them; the user decides or a recompile fixes them |
| Writing a learning from one occurrence | Follow the recurrence rules in `formats.md` |
| Ending a run without Connections Noticed | Always print it, even when it is empty |
