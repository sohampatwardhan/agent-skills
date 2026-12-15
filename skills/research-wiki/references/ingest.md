# Ingest Modes

Every mode does the same three things: normalize some input into a findings file
in `{FINDINGS}` (format and normalization rules in `formats.md`), run `compile
--session <slug>` on it, and end with Connections Noticed. Read `learnings.md`
first, as with every subcommand.

Name the output `{FINDINGS}/YYYY-MM-DD-<mode>-<slug>.json` unless the input
already has a session name. Never overwrite an existing findings file: raw
findings are immutable, so a re-import gets a new part (`--2`) or a new date.

## Enrichment (all modes, skip with `--no-enrich`)

For each source with a DOI or an exact title, fill missing metadata (authors,
year, venue, abstract, open-access link) from a scholarly metadata service the
environment can reach: a metadata MCP tool, or the public CrossRef, OpenAlex or
Semantic Scholar APIs over HTTP. Record which one in `agents_used`.

- A DOI that does not resolve, or resolves to different metadata, becomes `verify_state: phantom` and is dropped.
- If no service is reachable, keep the record with `verify_state: unavailable` and say so. Never fill fields from memory.
- Skip enrichment for non-scholarly sources (blog posts, internal notes, docs pages); mark them `source_type: other` or `documentation`.

## `--file <path>...`

Findings already on disk somewhere else (an export, a notes file, another tool's
output). Accept JSON in either shape from `formats.md`, Markdown, CSL-JSON or
BibTeX (sources only; ask the user for claims or extract them from abstracts and
mark `text_provenance: abstract`). Copy and normalize into `{FINDINGS}`; leave the
original where it was. `source_mode: manual`.

## `--adhoc`

After a quick lookup, web search or paper read in the current conversation that is
worth keeping. Collect the sources and claims from the conversation, enrich, and
write `source_mode: adhoc`, `depth: quick`. Only include claims actually stated
by a source you read in this conversation.

## `--paste`

The user pastes a report from an AI research assistant or a colleague.

1. Extract references: DOIs (`10\.\d{4,9}/[^\s"<>)\]]+`), URLs, and author-year citations (`(Lastname et al., 2023)`, `(Lastname & Lastname, 2023)`).
2. Resolve author-year citations to real works through enrichment; drop any that do not resolve.
3. Extract claims from headings and list items, and bind each to a resolved work. A claim with no resolvable work goes under "not substantiated" in the summary and is not compiled.
4. Pasted claims default to `confidence: medium` at most, `low` when only one work backs them. The paste's own prose is never cited.
5. `source_mode: paste_import`.

## `--zotero <session tag | collection>`

Pulls a research session from a Zotero library, such as one saved by a research
skill such as `deep-research`, if installed (it tags each session's items and
attaches a synthesis note).

**With Zotero MCP tools available:**
1. Find the items by tag or collection.
2. For each item read metadata (title, creators, year, DOI, venue, URL, Extra) and tags. Tags such as `unverified`, `preprint`, `unobtained`, `src:abstract`, `src:fulltext` map to `verify_state`, `is_preprint`, `obtained` and `text_provenance`.
3. Read the session's synthesis note if one exists; use it as `synthesis` and pull its claims, keeping each claim's source binding and dropping anything it lists as not substantiated.
4. Write the session-object JSON with `source_mode: zotero`, named `YYYY-MM-DD-<slug>.json` after the session's date and tag.

**Without them:** ask the user to export the items (CSL-JSON or BibTeX) and the
synthesis note (Markdown or HTML) into a folder, then run `ingest --file`.

## `--crossref <dir or files>`

Checks which works cited in a set of documents (reports, papers, slide decks,
HTML pages) are already in the wiki.

1. Extract DOIs and URLs from each document; dedupe per document.
2. Match each against article `sources:` frontmatter and Sources sections (plain text search across the wiki).
3. Write a findings file with `source_mode: crossref`: sources are only the matched works already in the wiki; one claim per document summarizing its evidence base (cited, in wiki, missing).
4. Compile, then create or update a synthesis page `topics/<name>-evidence-map.md` (`type: synthesis`, `provenance: derived`, `derived_from` = the matched articles):

```markdown
| Document | Works cited | In wiki | Not in wiki | Notes |
|----------|-------------|---------|-------------|-------|
| design-review.pdf | 14 | 9 | 5 | 2 cited works are preprints |
```

Works cited but missing from the wiki are candidate queries for a research skill.

## `--audit <list file>`

Checks wiki coverage for a checklist of items: a list of tools under evaluation,
standards, metrics, research questions. The list file is Markdown bullets or a
JSON array of `{id, name}`.

1. For each item, search the index and article bodies for its name, aliases and slug.
2. Record coverage: the article that covers it, its `papers` count and `confidence`, and the gaps it lists under Open Questions.
3. Write a findings file with `source_mode: audit`: sources are only works already in the wiki that mention the items; one claim per item summarizing its evidence status.
4. Compile, then print:

```
| Item | Wiki article | Papers | Confidence | Gaps |
|------|--------------|--------|------------|------|
| Example metric A | concepts/example-metric-a.md | 5 | medium | no replication study |
| Example tool B | MISSING | 0 | - | no page |
```

Items with no or low coverage are candidate queries for a research skill.
