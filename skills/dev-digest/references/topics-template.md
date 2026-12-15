---
# dev-digest configuration. Copy to <output_dir>/topics.md (default: digests/topics.md)
# and edit. Every setting is optional; the values shown are the defaults.
output_dir: digests          # relative to the project root; where digests, bibliographies and state.json go
default_lookback_days: 7     # used on the first run, before state.json has a last_run
max_items_per_topic: 5       # cap per topic section after ranking
tldr_items: 5                # 3-5 is the sweet spot
format: md                   # md | html | both
retain_days: 45              # how long reported items are remembered for dedupe
sources: [community, web, academic]   # drop a tier to skip it everywhere
context: [git]               # optional relevance signals: git (recent commits in this repo), focus (the list below)
exclude_file:                # optional path to a file of URLs/DOIs never to report (one per line)
save_academic_to_library: false   # true lets the academic tier file papers into a reference manager
---

# Digest topics

One `##` section per topic. The skill reads this file at the start of every run,
so edits apply on the next run. Keep 3-6 search terms per topic; more terms dilute
community search results.

Fields per topic:

- **tag**: short snake_case id, used in the bibliography and for dedupe stats.
- **terms**: quoted search phrases. The first two are the most important.
- **academic**: `yes` to include the academic tier for this topic, `no` to skip it
  (skip it for topics that live in release notes and forums, not papers).
- **sites** (optional): extra domains worth a `site:` query (official blogs, changelogs).
- **why**: one line on why you track this. Used to judge relevance and to write
  the "why it matters" notes, never printed verbatim.

## Focus (optional)

Things you are working on right now. Findings that touch these get a relevance
boost and a short "why it matters" note. Delete the list if you do not want it.

- Evaluating a WebAssembly runtime for a plugin system
- Adding offline sync to a notes app

## WebAssembly runtimes

- **tag**: `wasm_runtimes`
- **terms**: "WebAssembly runtime", "Wasmtime", "WASI preview", "component model", "wasm plugin system"
- **academic**: no
- **sites**: bytecodealliance.org, github.com/bytecodealliance
- **why**: Choosing a runtime for sandboxed plugins; track releases, benchmarks and WASI changes.

## Local-first software and CRDTs

- **tag**: `local_first`
- **terms**: "local-first software", "CRDT", "Automerge", "Yjs", "sync engine"
- **academic**: yes
- **why**: Offline sync design; track new libraries, production write-ups and research on merge semantics.

<!--
Template for a new topic:

## Topic name

- **tag**: `snake_case_tag`
- **terms**: "term one", "term two", "term three"
- **academic**: yes
- **sites**: example.com
- **why**: One line on why this matters to you.
-->
