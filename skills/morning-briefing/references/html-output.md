# HTML output

Use only when `output.format` is `html` or `both`, or the user asks for a page.
The HTML carries the same content as the Markdown briefing, no more.

## Technical rules

- One self-contained file: a `<!DOCTYPE html>` document, all CSS in a single
  `<style>` block, no external scripts, fonts, images, or CDN imports. It must
  open correctly from disk with no network.
- No JavaScript needed. Use native `<details>/<summary>` for collapsible parts.
- Bake every value in at generation time (times, counts, days remaining, flags).
- `<title>Briefing YYYY-MM-DD</title>` and
  `<meta name="viewport" content="width=device-width, initial-scale=1">`.
- System font stack: `system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`.
- Light and dark: define colors as CSS custom properties on `:root` and
  override them in `@media (prefers-color-scheme: dark)`.
- Responsive: single column under ~640px; CSS grid with `minmax()` above that.
  Nothing wider than the viewport.
- Escape all text that came from sources (email subjects, issue titles,
  commit messages) before inserting it into HTML.

## Layout (top to bottom)

1. **Header:** date, weekday, "generated HH:MM" in muted text.
2. **Focus:** three numbered cards. Each has the action, source link, and one
   "why now" line. A colored left border by kind: urgent, deadline, momentum.
3. **Today:** timeline of events with time, title, and a small type badge
   (`class`, `meeting`, `deadline`, `personal`, `focus`, `other`). All-day
   events first. Upcoming days in a collapsed `<details>`.
4. **Do today:** action items (email Action/Reply, assignments, review
   requests) as a checklist-style list. Static, not interactive.
5. **Code:** tiered `<details>` blocks. "Needs attention" (failing CI,
   `close?` suggestions, stale, local/unpushed) starts `open`; "Activity"
   (commit counts per repo, active issues) and "FYI" (post-close, maybe
   matches) start collapsed.
6. **Inbox:** counts by tag.
7. **Footer:** skipped sources with reasons or fix commands.

## Colors

Pick one accent per meaning and reuse it. Keep contrast at WCAG AA or better
in both themes. Suggested meanings: red for urgent and failing, amber for due
soon and stale, blue for informational, gray for muted and automated.

## Don'ts

- No publishing, uploading, or hosting step. Write the file locally and give
  the user its path.
- No tracking pixels, analytics, or remote images from emails.
- No redesign each run. Once the user likes a look, keep it stable.
