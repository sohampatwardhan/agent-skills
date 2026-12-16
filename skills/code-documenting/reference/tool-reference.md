# Tool Reference: Doc-Comment Syntax

Full syntax and one canonical, correct example per tool. Return to [SKILL.md](../SKILL.md) for the universal recipe and quick-reference table.

---

## Javadoc (Java)

**Block:** `/** … */` immediately above the element. The **first sentence** (up to the first period + space) becomes the summary shown in indexes.

**Block tags** (start a line, in this order): `@param name description`, `@return description`, `@throws ExceptionType condition` (alias `@exception`), `@see`, `@since version`, `@author`, `@version`, `@deprecated reason`.

**Inline tags** (used mid-text, in `{}`): `{@link Type#member}`, `{@linkplain …}`, `{@code literal}` (monospace, escapes HTML), `{@literal …}`, `{@value}`, `{@inheritDoc}`, and the newer `{@summary …}` / `{@return …}` for explicit control of the summary sentence.

Notes:
- Pair a `@deprecated` tag with the `@Deprecated` **annotation** — `javac`'s `dep-ann` lint warns when the tag exists without the annotation.
- `DocLint` (built into `javac`/`javadoc`) flags missing comments, bad references, and malformed HTML.

Tag descriptions (`@param`, `@return`, `@throws`) are terse phrases: lowercase start, no trailing period.

```java
/**
 * Applies a tier-based discount to a price.
 *
 * <p>The rate is 3% per tier level, so tier 0 applies no discount and tier 5
 * applies 15%. Uses {@link BigDecimal} arithmetic to avoid floating-point
 * rounding on currency values.
 *
 * @param price     the original price before any discount; must be non-null
 * @param tierLevel the customer tier, from 0 (none) to 5 (maximum)
 * @return the discounted price, {@code price - price * rate}
 * @throws IllegalArgumentException if {@code tierLevel} is outside 0..5
 * @since 2.4
 */
public BigDecimal applyDiscount(BigDecimal price, int tierLevel) { ... }
```

---

## Doxygen (C, C++, C#, PHP, Python, and more)

**Blocks:** any of `/** … */`, `/*! … */`, `///`, or `//!`. Commands begin with `\` **or** `@` — the two are interchangeable; `@` is the "Javadoc style."

**Common commands:** `@brief` (one-line summary; with `JAVADOC_AUTOBRIEF=YES` the first sentence is the brief automatically), `@details`, `@param[in,out] name desc`, `@tparam` (template param), `@return`, `@retval value desc`, `@throws`/`@exception`, `@note`, `@warning`, `@see`, `@code`/`@endcode`, `@author`.

**Structural commands** — use when the comment is *not* directly above the item, or to document files/groups: `@file`, `@class`, `@struct`, `@union`, `@enum`, `@fn`, `@var`, `@def`, `@namespace`, `@interface`. Member groups: `//@{` … `//@}` with `@name`.

Tag descriptions (`@param`, `@return`, `@throws`) are full sentences: capitalized start, trailing period.

```cpp
/**
 * @file  retry.hpp
 * @brief Backoff helpers for the retry subsystem.
 */

/**
 * @brief Computes an exponentially increasing backoff delay.
 *
 * The delay doubles each attempt (@c base_ms * 2^attempt). The exponent is
 * capped at 10 and the multiply saturates, so the result never overflows.
 *
 * @param attempt Zero-based retry number; values above 10 are treated as 10.
 * @param base_ms Base delay in milliseconds for the first attempt.
 * @return Delay in milliseconds, saturating at UINT64_MAX.
 */
uint64_t backoff_delay(uint32_t attempt, uint64_t base_ms);
```

---

## JSDoc (JavaScript) / TSDoc (TypeScript)

**Block:** `/** … */` above the declaration. JSDoc supports Markdown in descriptions.

**Core tags:** `@param {type} name - desc`, `@returns {type} desc` (`@yields` for generators), `@throws {Type} desc`, `@example`, `@deprecated`, `@typedef`, `@callback`, `@property`, `@augments`/`@extends`, `@template`, `@see`.

**Type syntax (JSDoc only):** union `{(number|string)}`, nullable `{?T}`, optional param `[name]`, default `[name=1]`, rest `{...string}`, array `{Object[]}`, member of a param object `employees[].name`.

**TSDoc (TypeScript):** same block, but **omit the `{type}`** — TypeScript already carries the types, and duplicating them invites drift. Describe meaning only: `@param name - desc`.

Tag descriptions (`@param`, `@returns`, `@throws`) are full sentences: capitalized start, trailing period.

```js
/**
 * Parses a **Markdown**-formatted config string into an object.
 *
 * @param {string} input - The raw config string.
 * @param {NumberLike} [priority=1] - Optional priority; defaults to 1.
 * @returns {Object} The parsed config.
 * @throws {SyntaxError} If the input is malformed.
 *
 * @example
 * // => { host: 'localhost', port: 8080 }
 * parseConfig('host=localhost\nport=8080');
 */
function parseConfig(input, priority) { ... }

/**
 * A number, or a string containing a number.
 * @typedef {(number|string)} NumberLike
 */
```

---

## Swift DocC (Swift)

**Block:** `///` (preferred) or `/** … */`. Turn an ordinary `//` comment into a doc comment by adding one more slash. The **first paragraph** is the summary; subsequent paragraphs are the discussion. Content is Markdown — **there are no `@tags`.**

**Callouts** (Markdown list items):
- `- Parameter name: description` for a single parameter, **or** a `- Parameters:` block with a nested list of `- name: description` items.
- `- Returns: description`
- `- Throws: description` — the conditions and error types.
- Other supported callouts include `- Note:`, `- Warning:`, `- Important:`, `- Precondition:`, `- Complexity:`.

Callout descriptions (`- Parameter`, `- Returns`, `- Throws`) are full sentences: capitalized start, trailing period.

```swift
/// Eats the provided specialty sloth food.
///
/// Sloths digest slowly, mostly while they sleep. Eating raises the sloth's
/// `energyLevel` by the food's `energy`.
///
/// - Parameters:
///   - food: The food for the sloth to eat.
///   - quantity: How many units to eat.
/// - Returns: The sloth's energy level after eating.
/// - Throws: `SlothError.tooMuchFood` if `quantity` exceeds 100.
mutating public func eat(_ food: Food, quantity: Int) throws -> Int { ... }
```

---

## rustdoc (Rust)

**Blocks:** `///` = **outer** doc comment (documents the item that follows). `//!` = **inner** doc comment (documents the enclosing item; use at the top of a module/crate root). Block forms `/** */` and `/*! */` also exist but the line forms are idiomatic. Content is Markdown; the first sentence is the summary.

**Conventional sections** (Markdown `#` headings, per the Rust API Guidelines) — use the ones that apply:
- `# Examples` — one or more runnable examples. **These are compiled and run as tests** by `cargo test`. Use `#`-prefixed lines to hide setup boilerplate while keeping the example compilable. When an example must not run or compile — e.g. the function is still a stub, panics by design, or needs external state — annotate the fence: ` ```no_run ` (compiles, not executed), ` ```ignore ` (neither), or ` ```should_panic `. If a real example isn't possible yet, omit the section rather than ship a failing doctest.
- `# Panics` — the conditions under which the function panics.
- `# Errors` — for functions returning `Result`, what each error variant means.
- `# Safety` — for `unsafe fn`, the invariants the caller must uphold.

Link to other items with intra-doc links: `` [`Easy`] `` resolving to a path.

Prose sections are full sentences: capitalized start, trailing period (already the convention in the example below).

```rust
/// Computes an exponentially increasing backoff delay for a retry attempt.
///
/// The delay doubles with each attempt (`base_ms * 2^attempt`). The exponent is
/// capped at 10, and the multiplication saturates — the result clamps to
/// [`u64::MAX`] rather than overflowing.
///
/// # Examples
///
/// ```
/// # use mycrate::backoff_delay;
/// assert_eq!(backoff_delay(0, 100), 100); // 100 * 2^0
/// assert_eq!(backoff_delay(3, 100), 800); // 100 * 2^3
/// ```
pub fn backoff_delay(attempt: u32, base_ms: u64) -> u64 { ... }
```

Crate-level (inner) documentation at the top of `lib.rs`:

```rust
//! Fast and easy queue abstraction.
//!
//! Provides an abstraction over a queue with these advantages:
//! - Fast
//! - [`Easy`]
//!
//! [`Easy`]: http://thatwaseasy.example.com
```
