# Data shapes and scoring

All files are UTF-8 JSON. `scripts/digest_items.py` reads and writes them.

## Contents

- Candidate item (what gatherers return)
- Candidates file (input to `rank`)
- Bibliography file (output of `rank`)
- State file
- Scoring rubric
- Dedupe rules

## Candidate item

| Field | Type | Req | Notes |
|---|---|---|---|
| `topic` | string | yes | Topic tag from `topics.md` |
| `type` | string | yes | `web` or `academic` |
| `title` | string | yes | As published |
| `url` | string | yes* | Direct link. *Academic items may give `doi` instead |
| `date` | string | yes | `YYYY-MM-DD` or full ISO; academic may use `YYYY-MM` or `YYYY`. Never relative ("7 days ago"): convert using the source's timestamp |
| `date_approx` | bool | no | `true` when the date was computed from a relative age with no source timestamp |
| `platform` | string | yes | `reddit`, `hn`, `x`, `bluesky`, `mastodon`, `youtube`, `linkedin`, `github`, `lobsters`, `blog`, `news`, `arxiv`, `semantic_scholar`, `openalex`, `other` |
| `excerpt` | string | yes | 1-2 sentences, written from the item itself |
| `topic_match` | number | yes | 0-3, set by the gatherer (rubric below). 0 is dropped |
| `authors` | string[] | academic | Web: the person or account; if none is visible, the site or project name (for example `["Bytecode Alliance"]`) |
| `engagement` | object | no | Any of `score`, `upvotes`, `likes`, `stars`, `comments`, `reposts`, `views`, `citations`. Only real numbers |
| `primary` | bool | no | `true` for official releases, changelogs, vendor or standards announcements |
| `doi` | string | no | Never invented |
| `journal` | string | no | Journal, venue or preprint server |
| `citation_count` | integer | no | Academic only |
| `context_note` | string | no | One line linking the item to a context signal |
| `found_by` | string | no | Which gatherer or tool found it, for the footer |

## Candidates file

Either a bare array of items, or:

```json
{
  "sources": {"community": "ok", "web": "ok", "academic": "fallback: OpenAlex via fetch"},
  "items": [ ... ]
}
```

`sources` is copied into the bibliography so the footer can report it.

## Bibliography file (`<output_dir>/YYYY-MM-DD.bib.json`)

Written by `rank --out`. It is both the companion bibliography and the input to
`commit`.

```json
{
  "digest_date": "2026-11-19",
  "generated_at": "2026-11-19T12:05:00Z",
  "window": {"start": "2026-11-12T12:00:00Z", "end": "2026-11-19T12:00:00Z"},
  "topic_order": ["wasm_runtimes", "local_first"],
  "sources": {"community": "ok", "web": "ok", "academic": "ok"},
  "stats": {"candidates": 64, "merged_duplicates": 9, "already_reported": 7,
            "excluded": 0, "out_of_window": 11, "off_topic": 5, "missing_url": 1,
            "over_cap": 21, "shown": 10},
  "overflow_by_topic": {"wasm_runtimes": 12},
  "tldr_refs": [3, 1, 7, 4, 9],
  "entries": [
    {"ref_number": 1, "topic": "wasm_runtimes", "type": "web", "title": "...",
     "url": "...", "date": "2026-11-18", "platform": "blog", "primary": true,
     "excerpt": "...", "topic_match": 3,
     "also_on": [{"platform": "hn", "url": "..."}],
     "score": 7.9,
     "score_parts": {"topic": 3, "recency": 1.4, "engagement": 0.5, "authority": 2, "bonus": 1}}
  ]
}
```

`entries` holds only the items shown in the digest, numbered in topic order then
score order, so `[N]` in the digest equals `ref_number`.

## State file (`<output_dir>/state.json`)

```json
{
  "version": 1,
  "last_run": "2026-11-19T12:00:00Z",
  "reported": {"url:https://example.com/post": "2026-11-19", "doi:10.1234/abcd": "2026-11-19"}
}
```

Keys are identity keys (see dedupe rules) mapped to the date first reported.
`commit` prunes keys older than `retain_days` and sets `last_run` to the window
end that `rank` received via `--until`, so the next run starts exactly where this
one stopped. Both files are written atomically with mode 0644.

## Scoring rubric (0-10)

| Part | Range | Rule |
|---|---|---|
| topic | 0-3 | Gatherer judgement. 3: squarely on topic and new. 2: on topic, incremental. 1: adjacent or passing mention. 0: keyword collision (dropped) |
| recency | 0-2 | Scales evenly from window start (0) to now (2). Undated: 0.5. Year-only: 0.5. Month-only: 1. Before the window: dropped |
| engagement | 0-2 | Log scale against a per-platform reference (for example 500 Reddit points, 300 HN points, 50k YouTube views, 50 citations). No numbers: 0.5 (neutral, so blogs and release notes are not punished) |
| authority | 0-2 | `primary: true`: 2. Peer-reviewed with DOI: 1.5. Preprint or academic without DOI: 1. Other: 0.5 |
| bonus | 0-1 | +0.5 per distinct extra host the same item appeared on (merged duplicates on the same host earn nothing); +1 for a `context_note`. Capped at 1 |

Ties break by title. Each topic keeps its top `max_items_per_topic`; the rest
are counted in `overflow_by_topic` and reported as "N more not shown".
`tldr_refs` takes the highest-scoring shown entries with topic part 2 or more,
up to `--tldr`; it may hold fewer, or none.

## Dedupe rules

Two candidates are the same item if they share any identity key:

1. `arxiv:<id>` from an arXiv URL (abs or pdf, any version) or an arXiv DOI.
2. `doi:<doi>`, lowercased, without the `https://doi.org/` prefix.
3. `url:<normalized>`: https, lowercase host, no `www.`/`m.`/`old.`, `twitter.com`
   folded to `x.com`, `youtu.be` folded to `youtube.com/watch?v=`, tracking
   parameters (`utm_*`, `ref`, `fbclid`, `si`, ...) and fragments removed, no
   trailing slash.
4. `title:<normalized>`: lowercase letters and digits only, at least 20 characters
   (shorter titles are too common to match on).

Within a batch, duplicates merge into the first-seen item: other URLs go to
`also_on`, missing fields (DOI, authors, engagement) are filled in, the more
precise date wins, and the topic with the higher `topic_match` wins. The main
`url` is kept canonical: an arXiv item always points at
`https://arxiv.org/abs/<id>` with no version suffix, and an https form beats an
http one. `also_on` entries identical to the main URL are dropped. Across runs,
any key already in `state.json` (or in `exclude_file`) drops the item.
