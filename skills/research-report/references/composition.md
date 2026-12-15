# Composition Reference

Read before composing. Covers section roles, the two required sections,
evidence grading, citations, voice, and a Markdown skeleton.

## Contents

1. Section roles
2. Executive Summary pattern
3. Implications and Recommendations pattern
4. Evidence grading
5. Citations and bibliography
6. Voice and tone
7. Markdown skeleton

## 1. Section roles

Classify each `##` section of the input by its heading:

| Role | Heading keywords |
|---|---|
| executive_summary | executive summary, key messages, tl;dr, bottom line |
| summary | summary, overview, abstract |
| background | background, context, introduction, problem |
| key_findings | key findings, findings, results |
| consensus | consensus, debate, agreement, disagreement |
| evidence_quality | evidence quality, evidence strength, certainty |
| comparison | vs, versus, comparison, compared, comparing, trade-offs |
| gaps | gaps, limitations, open questions, unknowns |
| recommendations | recommendations, implications, next steps, what this means |
| bibliography | bibliography, references, works cited, sources |
| not_substantiated | not substantiated, unverified, dropped claims |
| method | method, methodology, search strategy, how we searched |

Sections that match nothing keep their heading and order, placed after Key
Findings.

A `summary` section is not an executive summary. Keep it as background
material and still compose the Executive Summary.

Promote `###` subsections to their own sections when the parent compares
several independent dimensions (for example cost, accuracy, adoption, and
maintenance under one "Comparison" heading). Each dimension then gets its own
headline and verdict.

## 2. Executive Summary pattern

Based on the Cochrane Plain Language Summary structure.

```markdown
## Executive Summary

**Key messages**
- <Implication first, then the evidence>. <One clause on certainty.>
- <Second implication.>
- <Optional third.>

### What did we want to find out?
<1 to 2 sentences: the question and why it matters to this reader.>

### What did we find?
<2 to 3 sentences with numbers and narrative: "Seven of nine trials found...">

### How sure are we?
<2 to 3 sentences: overall grade, the main reason it is not higher.>

### What should happen next?
<2 to 3 sentences: the top recommendation and the biggest open question.>
```

Rules:
- Write it after the body, so it reflects what the report actually says.
- Every number in it appears, with a citation, in the body.
- It stands alone: someone who reads only this section should still act
  correctly.

## 3. Implications and Recommendations pattern

```markdown
## Implications and Recommendations

### Adopt <X> for <situation>
**Priority:** Critical | **Evidence:** High [3][7]
<Why, in 1 to 2 sentences. What remains uncertain.>

### Avoid <Y> until <condition>
**Priority:** High | **Evidence:** Moderate [2]
...

### Open questions
1. <Question that more research could answer.>
2. ...
```

Priority meanings:
- **Critical**: acting on it, or failing to, has large consequences. Do now.
- **High**: clear benefit and adequate evidence. Plan it.
- **Moderate**: worthwhile but low stakes, or evidence still thin. Consider it.

Priority and evidence grade are independent. A Critical action can rest on Low
evidence (say so), and High evidence can back a Moderate action.

## 4. Evidence grading

Grade each finding (not each paper) on a four-level scale adapted from GRADE.

| Grade | Meaning | Typical basis |
|---|---|---|
| **High** | Further research is very unlikely to change the conclusion | Several well-designed studies or a systematic review agree; direct, consistent, adequate size |
| **Moderate** | Further research may change the estimate | Good studies with some inconsistency, indirectness, or small samples |
| **Low** | Further research is likely to change it | Observational, few studies, small samples, or a single source |
| **Very low** | Very uncertain | Expert opinion, anecdote, preprints without corroboration, vendor claims |

Grade down for: inconsistent results, indirect evidence (a different
population, setting, or outcome than the reader cares about), small or
imprecise samples, risk of bias (conflicts of interest, no control group), or
abstract-only reading of a load-bearing claim.

Grade up for: large and consistent effects, a dose-response pattern, or
independent replication.

Non-academic sources: official documentation and standards bodies count as
High for "what does the system do" questions but not for "what works better"
questions. Benchmarks you can reproduce count as Moderate. Blog posts and
marketing count as Very low unless corroborated.

The Evidence Quality section shows how many findings sit at each grade (for
example "Findings: High 3, Moderate 5, Low 2"), then a short table of the strongest and weakest
evidence with the reason for each grade.

Provenance markers, carried through from deep-research when present:
- `fulltext`: the claim was located in the full text.
- `abstract`: only the abstract was read. Flag load-bearing claims.
- `secondary`: cited through another source. Grade down one level.

## 5. Citations and bibliography

**In-text, numbered (default):** `[3]`, `[3][5]`, or `[3, 5]`; ranges `[3-5]`.
Number in order of first appearance. Reuse a number for repeat citations.

**In-text, author-year:** `(Smith et al., 2023)`; bibliography sorted by first
author.

**Bibliography entry:**

```markdown
[3] Smith, J., Lee, K., & Park, M. (2023). [Title of the article](https://doi.org/10.1234/abcd.5678).
    *Journal Name*, 12(4), 101-118.
[4] Garcia, R. (2021). [Title of the report](https://example.org/report) (no DOI).
```

Rules:
- Link the title, not a trailing bare URL: `[Title](https://doi.org/<doi>)`.
  No DOI: link the title to the stable URL or catalog record and append
  `(no DOI)`. The HTML templates use the same style.
- Unverified sources: append `(unverified)`. Paywalled with a proxy link: give
  the DOI, not the personal proxy URL.
- Every in-text number has an entry; every entry is cited at least once.
- Never truncate. Long bibliographies may be collapsed in HTML with
  `<details>`, never cut.
- Do not cite a source you did not read as if you had. Cite the work you read
  and say what it reports.

**Not Substantiated** (when the input contained claims that failed checks):

```markdown
## Not Substantiated
- "<Claim>" was attributed to <source>, but the source does not state it.
- <Reference> could not be resolved (DOI does not exist); not cited.
```

## 6. Voice and tone

- Explain to a smart reader with no background in the field (Feynman test).
- Define every technical term on first use, in parentheses or a short clause.
- Expand every acronym on first use.
- Lead each section with the "so what", then the evidence.
- Never put methodology before implications. Method goes last, if at all.
- Prefer concrete examples over abstractions.
- Sentences of 15 to 20 words; 30 at most. Aim for a plain-language reading
  level in narrative sections.
- Never write "the literature suggests" or "studies show" without naming
  which studies and how many.
- Report counts with their denominator ("7 of 9 trials", not "most trials").
- Separate what the evidence shows from what you infer, and label inference.
- Follow the user's spelling conventions and any style rules in their project
  instructions.

## 7. Markdown skeleton

This is also the input format for `scripts/md_to_html.py`: keep
`**Evidence:**` and `**Priority:**` at the start of their own line, and write
bibliography entries as `[N] ...`.

```markdown
---
title: <Title>
date: <YYYY-MM-DD>
question: <The research question>
sources: <count>
evidence: { high: 0, moderate: 0, low: 0, very_low: 0 }   # count of findings per grade, not sources
visibility: private
---

# <Title>

## Executive Summary
...

## Key Findings

### 1. <Headline finding in one sentence>
**Evidence:** Moderate [2][4]
<Supporting detail.>

## Consensus and Debate
## Evidence Quality
## Gaps and Limitations
## Implications and Recommendations
## Bibliography
## Not Substantiated
## Method
```

Drop optional sections that would be empty rather than writing "None".
