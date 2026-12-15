---
name: dev-digest
description: >
  Use when the user wants a roundup of recent external developments on topics
  they follow: "dev digest", "daily digest", "news digest", "dev news", "what
  happened this week in X", "what's new in"
  a field or tool, or a recurring or scheduled briefing across community
  forums, social media, blogs, release notes and new papers. Also use when
  editing digest topics, re-running or backfilling a digest for a longer window
  (for example "digest for the last 7 days"), or asking for a digest without
  repeats from earlier ones. Not for researching a single question in depth,
  and not for a personal agenda of calendar, email, issues or deadlines.
license: MIT
metadata:
  version: "1.0.0"
---

# Dev Digest

Produce a dated, deduplicated digest of what changed in the outside world on the
topics the user cares about, with a numbered bibliography behind every claim.

**Core principle: fan out wide, then cut hard.** Gather from many sources in
parallel, then let a deterministic step dedupe against everything already
reported, drop what is stale or off-topic, score what is left, and cap each topic.
The digest only shows items that survive that cut, and every line traces to a
bibliography entry the agent actually saw.

Personal context (the current repo's recent commits, a focus list) decides what
gets boosted and annotated. It is never rendered as its own section; the digest
is about the outside world.

## Arguments

| Arg | Default | Effect |
|---|---|---|
| `--days=N` | from state | Lookback in days (ignores `last_run`) |
| `--window=36h` | from state | Lookback as a duration (`h` or `d`); beats `--days` |
| `--topics=a,b` | all | Only these topic tags, or ad-hoc phrases if no config exists |
| `--config=PATH` | `digests/topics.md` | Topics and settings file |
| `--out=DIR` | `output_dir` setting, else `digests/` | Where outputs go |
| `--format=md\|html\|both` | `md` | Digest file format |
| `--dry-run` | off | Gather, rank and render, but do not update `state.json` |

Natural-language equivalents ("last two weeks", "only the CRDT topic") map to the
same arguments.

## Configuration

One user-editable file, default `<project root>/digests/topics.md` (the project
root is the git root, or the working directory outside a repo). It has YAML front
matter for settings and one `##` section per topic: tag, search terms, whether to
search academic sources, optional extra sites, and a one-line "why".

- **First run, no config:** copy `references/topics-template.md` to the config
  path, tell the user to edit the example topics, and stop. Exception: if the
  user passed `--topics` or named topics in the request, run with those as ad-hoc
  topics and offer to save them. Per phrase: **tag** = the phrase in snake_case
  (`"Rust async runtimes"` becomes `rust_async_runtimes`); **terms** = the phrase
  itself plus 2-4 close variants or the main project names it implies;
  **academic** = `yes` for research-shaped fields (algorithms, ML, security,
  science), `no` for products, tools and releases; **sites** = the obvious
  official blog, changelog or GitHub releases page, if any; **why** = "requested
  ad hoc".
- **Paths:** everything is relative to the project root. Never hardcode a home
  directory. Outputs go to `output_dir` (default `digests/`):
  - `YYYY-MM-DD.md` (and/or `.html`): the digest
  - `YYYY-MM-DD.bib.json`: the bibliography, also the ranking record
  - `state.json`: last run time and identity keys of everything reported
- Settings and their defaults are documented in the template's front matter.

## Capabilities and fallbacks

Only web search is required. Detect the rest at the start and record what was used.
If no web search tool is available, stop and say so, or rank and render from a
candidates file the user supplies (`references/schemas.md` shape). In Codex, web
search must be enabled for the session.

| Need | Preferred | Fallback |
|---|---|---|
| Community (Reddit, X, YouTube, HN) | `last30days` skill | `site:` web searches; these often return nothing for Reddit and X, so coverage may shrink to HN only. Say so in the footer |
| Web, news, official releases | Web search | (required) |
| Academic papers | `deep-research` skill, search-only | Open indexes (arXiv, Semantic Scholar, OpenAlex, Crossref) via fetch or `site:` search |
| Parallel gathering | Subagents, one per tier or topic | Sequential passes, same briefs |
| Dedupe, scoring, state | `scripts/digest_items.py` via `python3` | Apply `references/schemas.md` rules by hand |
| Faster search, page fetch | Any connected search or fetch MCP | Built-in web search |

Never fail a run because an optional capability is missing. Note it in the footer.

## Workflow

`<skill-dir>` below is the directory containing this SKILL.md. `<scratch>` is
`<project root>/.scratch/dev-digest/`: put candidates and gatherer output there,
never in the output directory. Create it if missing; inside a git repo, if
`.scratch/` is not already ignored, add it to `.git/info/exclude` (local only, no
tracked file changes).

### 1. Initialize

1. Parse arguments. Resolve project root, config path and `output_dir`.
2. Read the config (or handle first run as above). Select topics (`--topics`
   filters by tag).
3. Compute the window:
   ```bash
   python3 <skill-dir>/scripts/digest_items.py window --state <output_dir>/state.json \
     [--days N | --window 36h] --default-days <default_lookback_days>
   ```
   It returns `start`, `end` (UTC), integer `days` (for tools that need whole
   days) and the basis used. Windows are capped at 30 days. Keep `start` and
   `end` for the whole run: step 3 passes both, and `end` becomes the next
   `last_run`, so items published while gathering are neither lost nor repeated.
4. Pick the file stem: `YYYY-MM-DD` (local date), or `YYYY-MM-DD-HHMM` if a
   digest with that date already exists in `output_dir`. The digest and its
   bibliography share the stem; nothing is overwritten.
5. Detect capabilities (table above).

### 2. Gather (fan out)

Read `references/sources.md` for per-tier methods, queries and the gatherer brief.

- Dispatch gatherers in parallel when subagents are available. A good split is
  one gatherer per tier, or per topic when there are more than four topics.
  Without subagents, run the same briefs one after another.
- Tiers: **A community**, **B web** (including official channels and paper
  announcements on social media), **C academic** (only topics with
  `academic: yes`), and optional **D context** (recent commits in this repo, the
  Focus list), which only informs `topic_match` and `context_note`.
- Each gatherer returns candidate items as JSON (`references/schemas.md`) and a
  status line (`ok`, `fallback: ...`, `skipped: ...`, `failed: ...`). Ask for at
  most about 10 candidates per topic per tier; the ranker cuts further.
- Gatherers must include only items they actually opened or saw in results, with
  a working URL, and must never invent engagement numbers or DOIs.
- Dates must be absolute. Convert relative ages ("7 days ago", "3h") using the
  source's own timestamp (API field, `<time datetime>`, feed date) when
  available; otherwise compute from the window end and set `date_approx: true`.

Merge all arrays into one candidates file with a `sources` status map.

### 3. Rank (dedupe, filter, score, cap)

```bash
python3 <skill-dir>/scripts/digest_items.py rank \
  --state <output_dir>/state.json --candidates <scratch>/candidates.json \
  --since <window start> --until <window end> \
  --per-topic <max_items_per_topic> --tldr <tldr_items> \
  --topic-order <tags in config order> [--exclude <exclude_file>] \
  --out <output_dir>/<stem>.bib.json
```

The script merges duplicates across platforms (same DOI, arXiv id, normalized URL
or title), drops anything already reported, excluded, older than the window or
scored off-topic, scores the rest 0-10 (topic match, recency, engagement,
authority, cross-source or context bonus), keeps the top N per topic, assigns
`ref_number`s and picks `tldr_refs` (only items with topic match 2 or more, so a
thin day yields fewer bullets). Merged items keep a canonical URL (arXiv as the
`abs` page with no version suffix). Files it writes are mode 0644. It prints the
stats.

If `python3` is unavailable, apply the same rules by hand from
`references/schemas.md` and write the bibliography file in the same shape.

If nothing survives, the script writes no file and prints `"out": null`. Do not
write a digest: report the stats (usually a quiet window or a too-short
`--window`) and stop without committing state.

### 4. Render

Read `references/output-format.md`. Render from the bibliography file:

1. Header: date, window (in local time with the timezone shown), source status
2. TL;DR: the `tldr_refs` items, one sentence each with why it matters; render
   only as many bullets as there are refs (zero means omit the section)
3. One section per topic in `topic_order`: linked title, `[N]`, platform, date,
   engagement, excerpt, and a "why it matters" line only where a `context_note`
   exists; "N more not shown" from `overflow_by_topic`
4. Bibliography, numbered by `ref_number`
5. Footer: source statuses, dedupe and filter counts, generation time

Write `<stem>.md` (and/or `<stem>.html`) to `output_dir`.

### 5. Commit state

Skip on `--dry-run`. Otherwise, after the digest file is written:

```bash
python3 <skill-dir>/scripts/digest_items.py commit --state <output_dir>/state.json \
  --bib <output_dir>/<stem>.bib.json --retain-days <retain_days>
```

This records every shown item's identity keys, prunes old keys, and sets
`last_run` to the window end so the next run picks up exactly there.

### 6. Report

Tell the user the digest path, the TL;DR bullets, and any source that fell back or
failed. Do not commit, push, publish or post the digest anywhere unless the user
asked for that in this request or their config says so.

## Scheduling

The skill runs unattended as long as nothing prompts. For a scheduled run, use the
host's scheduler (a scheduled or looping agent task, a cron job that starts the
agent headless, or a CI schedule) with a prompt such as "run dev-digest". In
unattended runs: never ask questions, skip any capability that wants input, and
always end with the digest path or a clear reason no digest was written.

## Quick reference

| Step | Input | Output |
|---|---|---|
| Configure | `references/topics-template.md` | `digests/topics.md` |
| Window | `state.json`, `--days`/`--window` | start, end, days |
| Gather | topics, window, capabilities | candidates JSON + source statuses |
| Rank | candidates, `state.json` | `YYYY-MM-DD.bib.json` + stats |
| Render | bibliography | `YYYY-MM-DD.md` / `.html` |
| Commit | bibliography | updated `state.json` |

| Situation | Do |
|---|---|
| No config | Copy the template, ask the user to edit, stop (unless topics were given) |
| `last30days` missing | `site:` searches on community domains |
| `deep-research` missing or interactive | Open scholarly indexes via fetch or `site:` |
| No web search tool | Stop and say so, or use a user-supplied candidates file |
| Reddit/X `site:` searches empty | Keep HN results, footer says "community: HN only" |
| No subagents | Run gatherer briefs sequentially |
| No Python | Apply schema rules by hand, same file shapes |
| Nothing new | No digest file, report stats, leave state untouched |
| Re-run same day | New file with `-HHMM`, window starts at last run |
| Backfill | `--days=N`; state still dedupes against earlier digests |

## Common mistakes

- **Rendering internal context as sections.** Commits and focus items only weight
  and annotate; the digest is about external developments.
- **Committing state before the digest exists.** If rendering fails, the items
  would be marked reported and never shown. Commit last.
- **Committing on `--dry-run`.** Dry runs must leave `state.json` untouched.
- **Ranking without `--until`.** Using "now" instead of the step-1 window end
  moves `last_run` past items published during gathering, and they are skipped
  forever.
- **Inventing numbers or DOIs.** Missing engagement scores as neutral; a guessed
  number distorts the ranking and misleads the reader.
- **Citing summaries instead of sources.** An answer-engine summary or a gatherer's
  paraphrase is a pointer; cite the page it points to, after seeing it.
- **Running every academic index for every topic.** Pick the 1-3 that fit; skip the
  academic tier for topics marked `academic: no`.
- **Letting a scheduled run block.** A reference manager asking where to save, or
  a missing config prompt, stalls an unattended digest. Fall back or stop cleanly.
- **Hardcoded paths.** Resolve everything from the project root and `output_dir`.
- **Writing scratch files into the output directory.** Candidates and gatherer
  output belong in a temporary directory; only the digest, bibliography and state
  live in `output_dir`.
