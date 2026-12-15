# Source fan-out

Three content tiers plus one optional context tier. Each tier has a preferred
path and a fallback. Web search is the only hard requirement: every tier can
degrade to it.

Every gatherer returns candidate items in the shape defined in
`references/schemas.md` (one JSON array per gatherer) and a status line for the
footer: `ok`, `fallback: <what was used>`, `skipped: <why>`, or `failed: <why>`.

## Contents

- Tier A: community (forums, social, video)
- Tier B: web (news, blogs, official channels, social posts via search)
- Tier C: academic (papers and preprints)
- Tier D: context (never rendered)
- Gatherer brief template

## Tier A: community

**Preferred: the `last30days` skill**, if installed. It covers Reddit, X, YouTube,
Hacker News and similar communities and returns engagement numbers.

- Invoke it once per topic with that topic's terms and the window length in days
  (round up; it cannot look back further than 30 days). Use its quick or compact
  mode if it has one; a digest needs breadth, not depth.
- If it is a script-backed skill, call the script through the interpreter as the
  skill's own SKILL.md documents (for example `python3 <skill-dir>/scripts/...`),
  never by executing the file directly. Give each call about a 5-minute timeout.
- Map its results into candidate items: keep `platform`, `url`, `date`, and every
  engagement number it reports (score/upvotes, comments, views, likes).

**Fallback: web search** per topic, restricted to community sites:

```
site:reddit.com <term>          site:news.ycombinator.com <term>
site:x.com <term>               site:youtube.com <term>
site:lobste.rs <term>           site:bsky.app <term>
```

Search results rarely carry engagement numbers; leave `engagement` empty rather
than guessing. The scorer treats missing engagement as neutral.

Expect thin results: `site:reddit.com` and `site:x.com` queries often return
nothing, because search engines index those sites poorly. Hacker News (also
reachable through the public Algolia search API with a date filter) is usually
the one that works. If only HN produced results, set the status to
`fallback: HN only (Reddit/X searches empty)` so the footer says so.

## Tier B: web

Always runs (it is also the universal fallback). Per topic:

1. General query: the first two terms plus a recency hint (the current month and
   year, or "this week"). Use the search tool's date filter when it has one.
2. Official channels: `site:<domain> <term>` for each domain in the topic's
   `sites`, plus the obvious ones for the topic (project blog, changelog, GitHub
   releases page).
3. Professional and social posts that `last30days` does not cover:
   `site:linkedin.com <term>`, and `site:x.com <term>` if Tier A was skipped.

Mark official release notes, changelogs, vendor announcements and standards
documents as `primary: true`. Primary sources outrank commentary about them.

Watch for paper announcements ("new paper", arXiv links, preprint threads).
Researchers often post on social media before papers reach academic indexes;
hand those links to the academic tier or record them as `type: academic`.

Optional MCP accelerators (use only if already connected, never required): a
search or answer engine MCP for faster queries, or a fetch tool to confirm a
page's date. Treat any generated summary as a pointer to sources, never as a
source itself.

## Tier C: academic

Run only for topics with `academic: yes`.

**Preferred: the `deep-research` skill**, if installed.

- Ask for the shallowest depth it offers, a date floor matching the window
  (year granularity is fine; the scorer drops older items), and at most 5 results
  per topic.
- Keep it non-interactive. If it wants to file papers into a reference manager
  and `save_academic_to_library` is false, ask it to search and verify only. If it
  insists on asking where to save, skip it and use the fallback instead; a
  scheduled digest must never block on a question.
- Keep its verification results: only cite items it marks as resolved. Drop
  anything it flags as unresolved or fabricated.

**Fallback: open scholarly indexes via web search or a fetch tool**:

| Index | Good for | Query hint |
|---|---|---|
| arXiv listing / API | CS, ML, physics preprints | `site:arxiv.org <term>` or the API sorted by submission date |
| Semantic Scholar | Cross-field, citation counts | `api.semanticscholar.org/graph/v1/paper/search?query=...&year=YYYY-` |
| OpenAlex | Broad coverage, open-access links | `api.openalex.org/works?search=...&filter=from_publication_date:YYYY-MM-DD` |
| Crossref | DOI metadata check | `api.crossref.org/works?query=...&filter=from-pub-date:YYYY-MM-DD` |
| Europe PMC | Life sciences, health | `www.ebi.ac.uk/europepmc/webservices/rest/search?query=...` |
| Papers with Code / GitHub | ML papers with code | `site:paperswithcode.com <term>` |

Pick the 1-3 indexes that fit the topic; do not hit all of them for every topic.
If a fetch tool is unavailable, the `site:` queries through web search work.

Record `authors`, `year` or `date`, `doi` when known, `journal` or preprint
server, and `citation_count` when the index reports it. Never invent a DOI;
leave it empty.

## Tier D: context (optional, never rendered)

Context makes ranking personal. It decides which findings get a relevance boost
and a "why it matters" note; it never becomes its own section.

- `git`: `git log --since="<window start>" --oneline --no-merges` in the current
  repository (skip silently outside a repo). Commit subjects hint at what is hot.
- `focus`: the Focus list in `topics.md`.
- Anything else the user names in their request ("I'm migrating to X this week").

Write a `context_note` on a candidate only when a specific signal connects to it
(for example "this repo pins version 28; 30 changes the plugin ABI"). Most items
should have none.

## Gatherer brief template

When dispatching a gatherer (parallel subagent or a sequential pass), give it:

```
Role: <tier> gatherer for a news digest.
Topic: <name> (tag <tag>). Why it matters: <why line>.
Terms: <terms>. Extra sites: <sites>.
Window: <start> to <end> (<days> days). Ignore anything older.
Method: <preferred path>; if unavailable, <fallback>.
Return: a JSON array of candidate items per references/schemas.md, at most
<N> items, plus one status line. Set topic_match 0-3 honestly. Include only
items you actually saw with a working URL. No summaries of things you did not open.
Dates: absolute YYYY-MM-DD. Turn "N days ago" into a date from the source's own
timestamp; if none exists, compute from <end> and set date_approx: true.
Authors: the visible person or account; if none, the site or project name.
```
