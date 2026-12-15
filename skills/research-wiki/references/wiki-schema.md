# Wiki Schema

Conventions for this research wiki. The LLM maintains the articles; this file is
co-evolved: when a convention changes, edit it here, note the change in `log.md`,
and apply it on the next compile or `lint --fix`.

## Layout

```
<wiki root>/
  SCHEMA.md             this file
  index.md              one row per article, grouped by type (the entry point for every read)
  log.md                append-only operation log
  synthesis-queue.md    candidate synthesis pages found during runs
  learnings.md          calibration notes: false positives, routing rules, thresholds
  aliases.json          canonical names for concepts and entities (curated)
  pending-aliases.json  proposed aliases waiting for review
  .compile-state.json   compile bookkeeping (do not hand-edit while a compile runs)
  topics/               broad subject areas (type: topic, or type: synthesis)
  entities/             named things: tools, libraries, models, datasets, standards, organizations, instruments
  concepts/             cross-cutting ideas that recur across topics
```

Raw findings live outside the wiki (default `research/findings/`) and are never edited.

## Article types and creation rules

| Type | Create when | Folder |
|------|-------------|--------|
| topic | 3+ unrouted papers or claims in a session share a theme | `topics/` |
| entity | a named tool, model, dataset, standard or organization appears 2+ times | `entities/` |
| concept | an idea appears in 3+ papers across 2+ sessions, or in 4+ topic articles | `concepts/` |
| synthesis | a query answer or queue entry connects existing articles in a way no page states | `topics/` or `concepts/` |

Below those thresholds, mention the item inline in the closest existing article
instead of creating a page. Thin pages multiply faster than they get filled.

Slugs are kebab-case of the canonical name from `aliases.json`
(`retrieval-augmented-generation`, not `rag`). One slug exists once across all
folders: check `entity_registry` in `.compile-state.json` before creating a page.

## Frontmatter

```yaml
---
title: Retrieval-Augmented Generation
type: topic                 # topic | entity | concept | synthesis
summary: One line used in the index and for query routing.
provenance: primary         # primary | derived | mixed
confidence: medium          # low | medium | high
papers: 12                  # distinct sources cited
claims: 31                  # distinct claims integrated
sources:                    # DOIs or URLs of the cited works
  - 10.1234/example.5678
  - https://example.org/report
related:                    # other articles, relative to the wiki root
  - concepts/vector-similarity-search.md
  - entities/example-vector-db.md
last_session: 2026-03-30-rag-evaluation   # session key: YYYY-MM-DD-<slug>
compiled_from:              # raw findings files, relative to the project root (append-only)
  - research/findings/2026-03-30-rag-evaluation.json
compile_date: 2026-03-30
sessions: [2026-03-30-rag-evaluation]   # session keys, append-only
derivation_depth: 0         # 0 primary; 1 built from articles; 2+ built from synthesis pages
derived_from: []            # required and non-empty when provenance is derived or type is synthesis
---
```

## Article body template

```markdown
# {Title}
> {trust banner, see below}

{2-4 sentence overview: what this is and why it matters in this wiki.}

## Key Findings
- {Finding} ({Author et al., Year}; doi or url) [coverage: medium - 2 sources]

## Consensus & Debate
- Agreement: ...
- Disputed: {claim A} (source) vs {claim B} (source). {What would settle it.}

## Timeline
- {Year}: {event or result} (source)

## Current State
{What is true now; practical implications; what to use or avoid.}

## Open Questions
- {Gap}: {why it matters; candidate research query}

## Related
- [Vector similarity search](../concepts/vector-similarity-search.md): {why related}

## Sources
- {Author, Year. Title. Venue. doi/url} [abstract only] [verify before citing]
- Raw findings: research/findings/2026-03-30-rag-evaluation.json
```

Sections may be empty but stay present so incremental updates have a home.

Claims backed only by unverified sources go under Open Questions as
`- Unconfirmed: {claim} ({source}) [unverified]` until a verified source backs them.

## Superseded lines

Updates append; they do not delete. When newer evidence replaces an older line
(a newer version of a benchmark, a retraction, a corrected figure), keep the old
line, strike it through, and name the session that superseded it. Add the new
line directly below:

```markdown
- ~~Model X leads the benchmark at 71% (Author, 2024)~~ superseded by 2026-05-01-llm-benchmarks
- Model Y leads the v2 benchmark at 78% (Author, 2026) [coverage: medium - 2 sources]
- ~~Method Z halves error rates (Author, 2023)~~ retracted, noted in 2026-06-10-method-z-followup
```

Sources that disagree at the same time are not superseded: record them under
Consensus & Debate. Lint `--fix` never strikes lines; only a compile with the
newer evidence does.

## What bumps the dates

New evidence (a source or claim integrated from a session) bumps `last_session`,
`sessions`, `compiled_from`, `compile_date`, `papers` and `claims`. A change that
only adds or fixes cross-links, wording or formatting bumps none of them, so
staleness checks stay honest.

## Trust banners

The first line after the H1 tells the reader how far to trust the page.
Recompute it whenever provenance changes.

- primary: `> Compiled from primary findings: {N} sources across {M} sessions. Last compiled {date}.`
- mixed: `> Mixed: primary findings plus synthesis from {k} wiki articles. Check the Sources section before citing.`
- derived: `> Synthesis derived from wiki articles ({list}). Not checked directly against primary sources; verify before citing.`

## Synthesis pages

Pages with `type: synthesis` or `provenance: derived` are built from other
articles, so their fields are derived too:

- `papers`: the number of distinct entries in the union of the `sources` of the articles in `derived_from` (lint checks this). `sources` holds that union.
- `claims`: claims the synthesis itself states.
- `confidence`: the lowest confidence among the `derived_from` articles, and never `high`. A synthesis is at most `medium`, and `low` when `derivation_depth` is 2 or more.
- `sessions`: the union of the `derived_from` articles' sessions. `last_session` is the latest of them. `compiled_from: []`.
- Lint leaves synthesis pages out of the stub and drift-multiplier checks. Their weakness shows in their inputs, which are checked.

## Coverage tags

Tag each finding or section with how many independent sources back it:
`[coverage: low - 1 source]`, `[coverage: medium - 2-3 sources]`,
`[coverage: high - 4+ sources]`. Lint reports every `[coverage: low` tag.

## Confidence

- **high**: 5+ verified sources, broad agreement, at least one full-text read.
- **medium**: 2-4 verified sources, or more sources with an open debate.
- **low**: 1 source, only preprints or unverified items, or abstract-only evidence.

Never raise confidence on the strength of pasted AI narrative, unverified items or
abstract-only evidence alone.

## Linking

- `related:` lists use paths relative to the wiki root.
- Body links are relative Markdown links (`../concepts/x.md`). `[[slug]]` also resolves when the slug is unique.
- Links are bidirectional where the relation is symmetric: when A gains a link to B, add A to B's `related:`.

## Metrics

- `cross_ref_density` = total distinct outbound article links / article count. Healthy wikis trend upward; below ~1.5 most pages are islands.
- `orphan_count` = articles with no inbound links.
- `avg_papers_per_article` = sum of `papers` / article count.
