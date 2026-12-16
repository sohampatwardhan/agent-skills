---
name: code-documenting
description: >-
  Use when writing or improving documentation comments for code — API doc comments, docstrings, doc-generator input — in Java (Javadoc), C/C++/others (Doxygen), JavaScript/TypeScript (JSDoc/TSDoc), Swift (DocC), or Rust (rustdoc); when adding or fixing /** */, ///, //!, or /*! */ comment blocks; or when structured @param / @returns / @throws / - Parameters: tags are needed for generated API pages.
license: MIT
metadata:
  version: "1.0.0"
---

# Code Documenting

## Overview

A documentation comment serves two readers at once: the developer scanning the source, and the doc generator that turns the comment into an API page. Both need the same thing.

**Core principle: document the contract and the rationale, not the mechanics.** The signature already states the types and names. The comment states what those parameters *mean*, what is *required* of them, what the code *guarantees*, and *why* it behaves as it does. If a sentence just re-narrates the code (`// increments i`), delete it.

This skill covers five doc-comment systems — **Javadoc, Doxygen, JSDoc/TSDoc, Swift DocC, rustdoc** — plus the practices common to all of them. Use the [quick reference](#quick-reference) to pick the right syntax, then [reference/tool-reference.md](reference/tool-reference.md) for the full per-tool spec and a canonical example.

## When to Use

- Adding or revising public API doc comments in any of the five ecosystems
- A doc generator (javadoc, Doxygen, JSDoc, DocC, `cargo doc`) needs to consume the comments
- Retrofitting docs onto undocumented functions, classes, modules, or files
- Reviewing whether existing comments are correct, complete, and non-redundant

**Not for:** inline `// TODO` / `// FIXME` markers, commit messages, or long-form prose docs (README, guides). Those are different concerns.

## The universal doc-comment recipe

Every function/method doc comment, in **every** tool, is assembled from these parts **in this order**. Include the parts that apply; for a public API, never skip one that does apply.

1. **Summary** — one sentence. This first sentence is special: Javadoc, JSDoc, DocC, and rustdoc all pull it into summary tables and index pages. Keep it self-contained and specific; put the period in. Avoid abbreviations containing a period-and-space (e.g., "e.g.", "i.e.", "etc.") inside it — Javadoc, JSDoc, and rustdoc all extract the summary up to the first period-space and will cut it short there. (Swift DocC is not affected: its summary boundary is the first paragraph, not a period.)
2. **Details / discussion** — behavior, side effects, constraints, edge cases, and the **why**. This is where rationale lives (why the cap, why `BigDecimal`, why the 30s buffer).
3. **Parameters** — for each: its *meaning* and *valid range/units*, not its type (the type is already in the signature, except in dynamically-typed JS where JSDoc adds it). Document parameters in declaration order, not alphabetical or by perceived importance.
4. **Return** — what the value *means* and its units, not just "the result".
5. **Failure modes** — every exception, error, or panic the caller can trigger, and the condition that triggers it. Rust splits these into `# Errors` (returned `Result`) and `# Panics` (aborts).
6. **Example** — a short, runnable usage snippet. In rustdoc, examples are compiled and tested; keep them real.

### When each part applies

| Part | Applies when |
|---|---|
| Parameters | the signature has 1 or more documentable parameters |
| Return | the return type is not void-equivalent (`void`, `Unit`, `()`, `Void`, or no return type) |
| Failure modes | the function can throw, panic, or return an error/failure value (checked or unchecked exception, `Result::Err`, `throws`, `NSError`, a rejected promise, etc.) |

Skip a part only when its predicate is false — not on a case-by-case feel for whether it "seems"
needed.

**Public API**, per language, means:

| Language | Public API means |
|---|---|
| Java | `public` or `protected` members of a `public` type |
| TypeScript / JavaScript | `export`ed declarations (including re-exports) |
| Rust | `pub` items (`pub(crate)` counts only when the crate itself is the published library boundary) |
| Swift | `public` or `open` |
| C / C++ | declared in an installed/public header, not `static` and not confined to an unexported translation unit |

For a public-API member, include every part whose predicate above is satisfied — never skip one
that applies. For a member that is **not** public API: write only the summary sentence, unless
the target file's existing convention already documents non-public members fully (see "Choosing
the target tool" below for how to detect that) — then match the existing convention instead.

## Comment the *why*, not the *what*

| Instead of (restates code) | Write (adds information) |
|---|---|
| `// loop over users` | `// Skip disabled users; the billing job must not touch them.` |
| `@param retries the number of retries` | `@param retries max attempts before giving up; 0 disables retrying` |
| `// multiply by 0.03` | `// 3% discount per tier level (tier 5 == 15% off)` |
| `/// Returns a u64.` | `/// Returns the delay in ms, saturating at u64::MAX instead of overflowing.` |

Skip the comment entirely only when **all** of these hold: zero parameters beyond `self`/`this`;
no side effects (no I/O, no mutation of shared state, nothing thrown or returned as an error); and
the name plus return type together state the full behavior with nothing left to add. If any one
of these is false, write the comment — don't rely on a feel for "trivial." Save words for the non-obvious: invariants, units, ownership/lifetime, thread-safety, side effects, and the reason a surprising line exists.

Document **known limitations and caveats** too — if the contract breaks outside a stated range (e.g. undefined behavior when a bound is negative), say so as a limitation. Documenting a caveat is not the same as fixing a bug; when you spot a genuine defect, flag it to the user separately rather than only burying it in a comment.

## Quick reference

| Language | Tool | Comment block | Params | Return | Failures | Signature marker |
|---|---|---|---|---|---|---|
| Java | Javadoc | `/** … */` | `@param name desc` | `@return desc` | `@throws Type desc` | first sentence = summary; inline `{@link}`, `{@code}` |
| C, C++, C#, others | Doxygen | `/** */`, `/*! */`, `///`, `//!` | `@param`/`\param` | `@return`/`\return` | `@throws`/`@exception` | `@brief`, `@file`, `\` and `@` are interchangeable |
| JavaScript | JSDoc | `/** … */` | `@param {type} name - desc` | `@returns {type} desc` | `@throws {Type} desc` | types go in `{braces}`; `[opt]`, `[opt=def]`, `...rest` |
| TypeScript | TSDoc | `/** … */` | `@param name - desc` | `@returns desc` | `@throws desc` | **omit `{types}`** — the compiler has them |
| Swift | DocC | `///` or `/** */` | `- Parameter x:` or `- Parameters:` list | `- Returns:` | `- Throws:` | Markdown callouts, **no `@tags`** |
| Rust | rustdoc | `///` (outer), `//!` (inner) | Markdown prose / `# Arguments` | prose / `# Returns` | `# Errors`, `# Panics`, `# Safety` | Markdown headings; `# Examples` are compiled & tested |

Full syntax, tag lists, and one canonical example per tool: **[reference/tool-reference.md](reference/tool-reference.md)**.

## Choosing the target tool

- One tool per language ecosystem — match the language, don't mix syntaxes.
- **TypeScript:** use JSDoc-style blocks but drop the `{type}` annotations (TSDoc) — repeating types the compiler already knows is noise and can drift.
- **Doxygen** is the exception: it documents many languages (C, C++, C#, PHP, Python, and more). Reach for it when the project already uses it, or for C/C++ where there is no single native tool.
- Detect the convention to match, in this order: (1) an existing doc-comment block elsewhere in
  the target file — mirror its tool and style; (2) failing that, project configuration (a
  `Doxyfile` means Doxygen, a `Cargo.toml` means rustdoc, a `tsconfig.json` or ESLint config means
  TSDoc for `.ts`/`.tsx`); (3) failing that, the language default from the quick-reference table
  above.

## Common mistakes

| Mistake | Fix |
|---|---|
| Restating the signature (`@param x the x value`) | State meaning, units, valid range, or role |
| Documenting *what* the code does line-by-line | Document *why*; delete narration of obvious code |
| Omitting failure modes | List every exception/error/panic and its trigger |
| Repeating types in TypeScript TSDoc | Let the compiler own types; describe meaning only |
| Using `@param`/`@return` in Swift or Rust | DocC uses `- Parameter:`/`- Returns:`; rustdoc uses Markdown sections |
| Rust: burying panics in prose | Give panics/errors their own `# Panics` / `# Errors` section |
| A summary that only makes sense in context | Make the first sentence self-contained; it appears alone in indexes |
| Example code that no longer compiles | In rustdoc examples run as tests — keep them real; use `#`-hidden lines for boilerplate |
| Marking `@deprecated` (Javadoc) without `@Deprecated` | Pair the tag with the annotation so the compiler agrees |
