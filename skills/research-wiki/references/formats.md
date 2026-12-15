# File Formats

Data shapes the skill reads and writes. Article frontmatter and body layout are in
`wiki-schema.md`.

## Contents
- Findings input (JSON and Markdown)
- Normalization rules
- `.compile-state.json`
- Recent Activity lines
- `aliases.json` and `pending-aliases.json`
- `log.md` entries
- `synthesis-queue.md` entries
- Connections Noticed block
- `learnings.md` write rules

## Findings input

Files live in `{FINDINGS}` and are named `YYYY-MM-DD-<slug>.json|md`. The
**session key** is that name without the extension or part suffix,
`YYYY-MM-DD-<slug>`, and is used everywhere: state, `last_session`, `sessions`,
the queue and the log. The same slug on two dates is two sessions. A session
split across several files uses a double hyphen before the part name:
`2026-03-30-rag-evaluation--web.json` and `2026-03-30-rag-evaluation--papers.json`
are one session, `2026-03-30-rag-evaluation`. Files ending in `-plan.json|md` are
research plans and are skipped. A `session` field inside a file is informational;
the file name decides the key.

### JSON, record list

A list of source records, each carrying its own claims. This is the record shape
used by a research skill such as `deep-research`, if installed; any tool that
emits it works. A JSON record with no `verify_state` counts as `unverified`.

```json
[
  {
    "title": "Exact Paper Title",
    "authors": ["Last, First"],
    "year": 2024,
    "doi": "10.1234/example.5678",
    "venue": "Proceedings of an Example Conference",
    "url": "https://publisher.example/landing",
    "source_type": "journal|conference|preprint|book|report|documentation|other",
    "is_preprint": false,
    "verify_state": "verified|phantom|unverified|unavailable",
    "text_provenance": "abstract|fulltext",
    "obtained": true,
    "claims": [
      {"text": "One finding or statistic.", "verbatim_quote": "...", "source_doi_or_url": "10.1234/example.5678", "supported": true}
    ]
  }
]
```

### JSON, session object

```json
{
  "session": "2026-03-30-rag-evaluation",
  "date": "2026-03-30",
  "query": "How should retrieval-augmented generation systems be evaluated?",
  "source_mode": "deep_research|adhoc|paste_import|zotero|crossref|audit|manual",
  "synthesis": "Short narrative of what the session found.",
  "recommendations": ["..."],
  "papers": [ { "...record fields as above, claims optional..." } ],
  "claims": [
    {"text": "...", "source": "10.1234/example.5678", "confidence": "low|medium|high", "concepts": ["retrieval evaluation"]}
  ]
}
```

`synthesis` and `recommendations` are the emphasis signal for compile: findings
they stress get prominence in Key Findings and Current State.

### Markdown

```markdown
---
session: 2026-03-30-rag-evaluation
date: 2026-03-30
source_mode: manual
query: How should retrieval-augmented generation systems be evaluated?
---
# Summary
Short narrative of what was found.

# Sources
- Author, A. (2024). Title. Venue. https://doi.org/10.1234/example.5678
- Example Org (2025). Report title. https://example.org/report
- Someone, B. (2023). A title that did not resolve. https://doi.org/10.9999/nope [phantom]

# Claims
- Retrieval quality and answer faithfulness should be measured separately. [10.1234/example.5678]
- ...
```

Every Markdown source is `unverified` unless marked. Add a tag at the end of the
source line:

| Tag | Meaning |
|-----|---------|
| `[verified]` | DOI or URL resolved and title, authors and year matched (checked by a tool, by enrichment during ingest, or by the user) |
| `[phantom]` | DOI did not resolve or resolved to a different work; dropped |
| `[unavailable]` | could not be checked yet; held |
| `[abstract only]`, `[preprint]` | as `text_provenance: abstract` and `is_preprint: true` |

Untagged sources stay `unverified` until enrichment confirms them. A claim
binds to the sources in its trailing brackets.

## Normalization rules

Apply while reading any findings file:

- Dedupe sources by DOI (case-insensitive), then by normalized title + year.
- Skip records with `verify_state: phantom`: they never enter the wiki. List them in the compile summary.
- `unavailable`: hold. Compile the rest of the session and report the held records.
- `unverified` sources and unsupported claims (`supported: false`) may appear in Sources tagged `[unverified]`, but never raise confidence. A claim whose only support is unverified goes under Open Questions as `Unconfirmed: {claim} ({source}) [unverified]`, not under Key Findings. It moves up once a verified source backs it.
- `text_provenance: abstract` or `obtained: false`: tag the source `[abstract only]` / `[verify before citing]`.
- Preprints with a `published_version_doi`: cite the published version, keep the preprint as a secondary link.
- Narrative written by an AI tool (a pasted report, a model's summary) is never a source. Only the works it cites can be, after they resolve.

## `.compile-state.json`

```json
{
  "version": 1,
  "last_compiled": "2026-03-30",
  "processed_sessions": {
    "2026-03-30-rag-evaluation": {
      "status": "complete",
      "files": ["research/findings/2026-03-30-rag-evaluation.json"],
      "articles_touched": ["topics/rag-evaluation.md", "concepts/answer-faithfulness.md"],
      "compiled_at": "2026-03-30T14:05:00Z",
      "routing": "aliases"
    }
  },
  "entity_registry": ["rag-evaluation", "answer-faithfulness"],
  "total_sessions_compiled": 1,
  "total_articles": 2,
  "quality_metrics": {"concept_count": 1, "orphan_count": 0, "cross_ref_density": 1.0, "avg_papers_per_article": 4.5, "compile_date": "2026-03-30"}
}
```

- Written by `wiki_tools.py state start|complete <session>`; do not hand-edit.
- Keys of `processed_sessions` are session keys (`YYYY-MM-DD-<slug>`).
- `status`: `in_progress` while compiling, `complete` when done. An `in_progress` entry older than 30 minutes is a failed run and is recompiled.
- `entity_registry` is a flat list of bare article slugs (not session keys), not a dict. Test membership with `slug in entity_registry`.
- `routing`: `aliases` (aliases files only), `full` (an optional external concept index answered every lookup), or `partial` (it failed part-way and aliases took over). Never mix within one session; see SKILL.md.
- Timestamps are ISO 8601 UTC.

## Recent Activity lines

The last 20 lines live at the bottom of `index.md` under `## Recent Activity`;
`log.md` keeps the full history. One line per operation that changed pages:

```
- 2026-03-30 | compile | 2026-03-30-rag-evaluation | created: topics/rag-evaluation.md | updated: none
- 2026-04-02 | query | How do retrieval metrics relate to answer quality? | created: topics/retrieval-vs-answer-quality.md | updated: topics/rag-evaluation.md
- 2026-04-05 | synthesize | SC-2026-04-05-001 | created: concepts/x.md | updated: topics/a.md, topics/b.md
- 2026-04-06 | lint --fix | 4 cross-references, 1 stub folded | created: none | updated: topics/a.md, concepts/y.md
```

`wiki_tools.py state complete` writes the compile line; write the others by hand.

## `aliases.json` and `pending-aliases.json`

```json
{
  "retrieval-augmented-generation": {
    "name": "Retrieval-Augmented Generation",
    "type": "concept",
    "aliases": ["RAG", "retrieval augmented generation", "retrieval-augmented LLM"]
  }
}
```

`aliases.json` is curated: the agent may add an alias when the match is
unambiguous, otherwise it proposes one:

```json
[
  {"alias": "grounded generation", "canonical": "retrieval-augmented-generation", "state": "proposed", "proposed_date": "2026-03-30", "evidence": "used interchangeably in 2 sessions"}
]
```

`state` moves `proposed` -> `reviewed` -> `approved` (then copied into
`aliases.json`) or `rejected`. Routing consults `approved`, then `reviewed`, then
`proposed` entries, in that order of preference.

## `log.md` entries

Append-only, newest last. One heading per operation:

```markdown
## [2026-03-30] compile | 2026-03-30-rag-evaluation
Sessions compiled: 1
Created: topics/rag-evaluation.md, concepts/answer-faithfulness.md
Updated: none
Sources processed: 9 (skipped: 1 phantom, held: 0)
Claims processed: 23
Quality: orphans=0, cross_ref_density=1.0, avg_papers=4.5

## [2026-04-02] query | How do retrieval metrics relate to answer quality?
filed_back: true -> topics/retrieval-vs-answer-quality.md

## [2026-04-02] file-back | BLOCKED - {question}
reason: derived_from could not be confirmed

## [2026-04-05] lint --fix
Added 4 cross-references; folded concepts/ranking-depth.md into topics/rag-evaluation.md
```

## `synthesis-queue.md` entries

```markdown
## SC-2026-04-05-001
- **Type**: cross_article_gap | contradiction | evidence_pattern | missing_entity
- **Discovered**: 2026-04-05 during compile (2026-04-05-llm-benchmarks)
- **Surprising**: Yes - {one-line hook}
- **Articles involved**: topics/rag-evaluation.md, concepts/answer-faithfulness.md
- **Sessions**: 2026-03-30-rag-evaluation, 2026-04-05-llm-benchmarks
- **Connection**: {2-4 sentences: the connection and what a synthesis page would answer}
- **Recurrence**: 1
- **Status**: pending | awaiting-confirmation | synthesized | rejected
```

When the same connection is noticed again, increment `Recurrence` and append the
session to `Sessions` instead of adding a new entry.

## Connections Noticed block

Printed at the end of every operation:

```
## Connections Noticed (3 total)
-> [SURPRISING] topics/rag-evaluation.md and concepts/answer-faithfulness.md
   share 6 sources but do not link to each other; likely a missing synthesis page
   [queued as SC-2026-04-05-001]
-> [CALIBRATION] "RAG" appeared unrouted in 2 sessions; proposed alias for retrieval-augmented-generation
-> [SKIPPED] 31 routine co-occurrences below the surprise threshold
```

With nothing to report: `## Connections Noticed (0) - nothing above surprise threshold`.

## `learnings.md` write rules

Sections: False Positives, Routing Conventions, Compile Calibration, Metrics.

- **False positive**: write only after the same pattern was flagged and judged routine 3+ times, and ask the user first. Example: `"Container runtime + orchestrator co-occur in every deployment session" - routine pairing - discovered 2026-04-05`.
- **Routing convention**: write once the same routing was confirmed in 2+ sessions. Example: `"RAG" -> concepts/retrieval-augmented-generation.md - confirmed 2026-04-05`.
- **Calibration**: write a threshold change only when the Metrics table shows it improves precision. Example: `Benchmark-survey sessions produce many concept candidates; require 4 papers, not 3, before creating a concept page`.
- **Metrics**: one row per run that produced Connections Noticed. After the user reacts to flagged items, fill true and false positives and precision.
