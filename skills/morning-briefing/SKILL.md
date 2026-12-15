---
name: morning-briefing
description: >
  Use when the user asks for a morning briefing, daily briefing, daily digest,
  start-of-day summary, or "what's on today", "start my day", "what should I
  work on", "what's due", "what did I miss", "catch me up", "today's
  priorities", "my agenda", or a consolidated view across calendar, email,
  GitHub issues and pull requests, git activity, and course deadlines.
  Keywords: briefing, daily standup prep, agenda, inbox triage, review
  requests, open issues, stale branches, unpushed commits, assignments due,
  Canvas, LMS, gws, gh.
license: MIT
metadata:
  version: "1.0.0"
---

# Morning Briefing

Build a personal daily briefing from whatever sources are available: calendar,
email, GitHub, local git repos, and a course LMS. Triage everything into what
needs action today, reconcile recent commits with open issues, and write a
briefing someone can read in two minutes.

**Core principle: read everything, change nothing, surface only what matters
today.** Every source is optional and read-only. A missing source is one line
in the briefing, never a blocker. Brevity beats completeness: if an item does
not change what the reader does today, leave it out or collapse it.

## Configuration

Look for a config file in this order and use the first one found:

1. `.morning-briefing.yaml` in the current project root
2. `${XDG_CONFIG_HOME:-$HOME/.config}/morning-briefing/config.yaml`

No config file means defaults: every source on `auto`, the current repo (if
inside one) as the only repo, Markdown output. See `config.example.yaml`.

| Key | Default | Meaning |
|-----|---------|---------|
| `sources.<name>` | `auto` | `auto` (use if detected), `on` (warn if missing), `off` |
| `repos` | current git repo | Local repo paths to scan; `~` and relative paths allowed. Each entry is a path or `{path, github: owner/repo}` |
| `repos[].github` | parsed from `git remote get-url origin` | GitHub repo used to look up issue refs; no GitHub remote means no lookups for that repo |
| `github.scope` | `@me` | `@me` (everything involving me) or a list of `owner/repo` |
| `issue_pattern` | `#\d+` | Extra regex for issue refs (for example `[A-Z]+-\d+` for Jira-style keys) |
| `lookback_hours` | since last run, max 72 | Window for email, chat, and commits |
| `stale_days` | 14 | Open work with no activity this long is flagged stale |
| `calendar.keywords` | see below | Extra words that classify events |
| `email.query` | see Email below | Gmail search query for triage |
| `output.format` | `markdown` | `markdown`, `html`, or `both` |
| `output.dir` | `${XDG_STATE_HOME:-$HOME/.local/state}/morning-briefing` | Where files go. Outside any repo by default so email subjects never land in version control; set a project folder (e.g. `./briefings`) explicitly if wanted |
| `output.stdout` | `true` | Also print the Markdown briefing in the reply |
| `max_items` | 5 | Cap per section before collapsing into "+N more" |

Never hardcode a home directory path. Expand `~` at runtime.

## Workflow

### 1. Detect sources (one pass, fast)

| Source | Detect | Auth check |
|--------|--------|------------|
| Calendar + email | `command -v gws`, or an MCP server whose name clearly says Google Calendar or Gmail. A lookalike tool name such as `list_calendar_events` on some other server (an LMS, a project tool) does not count | `gws auth status` shows `"token_valid": true` |
| GitHub | `command -v gh` | `gh auth status` exits 0 |
| Git | `git -C "$REPO" rev-parse --git-dir` succeeds | none |
| LMS | a course LMS MCP server (for example Canvas) is listed | first read call succeeds |
| Chat | a chat MCP server is listed and `sources.chat` is not `off` | first read call succeeds |

If a source needs login, skip it and tell the user the exact command to run
themselves (`gws auth login`, `gh auth login`, or the MCP server's own setup
step). Never ask for, read, paste, or store passwords, tokens, or API keys.

If an auth check fails because the network is unreachable (connection,
DNS, or timeout errors, common in sandboxed hosts), mark the source
**unreachable**, not logged out, and don't suggest a login command.

### 2. Gather (parallel if possible)

If the host supports parallel subagents, give each source its own worker and
ask for a compact structured summary back, not raw output. Otherwise gather
sequentially. Retry a failing call once, then mark the source skipped with a
reason. Compute `today`, weekday, local timezone, and the lookback window
`N` in whole hours first (hours since `last_run` from the state file in
`output.dir`; cap at 72; first run uses 24). Don't compute dates with
platform-specific `date` flags; pass relative times to tools instead.

**Calendar**
```bash
gws calendar +agenda --today
gws calendar +agenda --days 3      # upcoming deadlines and prep
```
Classify each event (first match wins, case-insensitive; extend with
`calendar.keywords`): `class` (lecture, lab, recitation, office hours) /
`meeting` (sync, standup, 1:1, interview, call) / `deadline` (due, exam,
submit) / `personal` (doctor, dentist, gym, family) / `focus` (focus, deep
work, study) / otherwise `other`. Flag **prep needed** for any meeting or
class in the next 24h whose title matches an open issue, PR, course, or
assignment.

**Email**
```bash
gws gmail +triage --max 30 --query 'is:unread newer_than:3d (is:important OR category:primary)'
```
Triage must never mark mail as read or change labels. `+triage` is read-only;
if unsure whether a command or MCP tool has side effects, use plain listing
instead (`gws gmail users messages list --params '{"userId":"me","q":"..."}'`,
then `messages get` with `"format":"metadata"`). With an email MCP server,
use only its list/search/read tools.
Tag each message: `Action` (needs my reply or decision), `Reply` (answer to
something I sent), `FYI`, or `Automated` (CI, notifications, newsletters).
Only `Action` and `Reply` can reach the briefing's action list; summarize the
rest as counts.

**GitHub** (scope `@me`; for a repo list add `--repo owner/repo` per repo)
```bash
gh search prs   --review-requested=@me --state=open --json repository,number,title,author,updatedAt,url
gh search prs   --author=@me          --state=open --json repository,number,title,isDraft,updatedAt,url
gh search issues --assignee=@me       --state=open --json repository,number,title,labels,updatedAt,url
```
For my open PRs, get checks and review state per repo:
`gh pr list --repo R --author @me --json number,title,statusCheckRollup,reviewDecision`.

**Git** (each repo; skip a repo that errors, don't abort)
```bash
git -C "$REPO" log --all --no-merges --since="$N hours ago" --pretty=format:'%h|%an|%aI|%D|%s'
git -C "$REPO" status --porcelain --branch                  # uncommitted changes, ahead/behind
git -C "$REPO" log --oneline --branches --not --remotes     # commits on no remote
git -C "$REPO" for-each-ref --format='%(refname:short) %(upstream)' refs/heads   # empty upstream = never pushed
git -C "$REPO" stash list
git -C "$REPO" remote get-url origin                        # owner/repo if repos[].github unset
git -C "$REPO" symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null \
  || git -C "$REPO" config init.defaultBranch || echo main  # default branch
```
Split each log line on the first four `|` only; subjects may contain `|`.
Don't use `git log '@{u}..'`: with no upstream it exits 128 and prints nothing.
Parse `owner/repo` from both `https://github.com/owner/repo(.git)` and
`git@github.com:owner/repo(.git)`.

**LMS** (read-only tools only): upcoming assignments and to-do items for the
next 7 days, unsubmitted items, new announcements in the lookback window.

**Chat** (optional): direct messages and mentions in the lookback window.

### 3. Spot signals in messages

Scan email, chat, and LMS announcements for signals that change today's
priorities. Note source, sender, and what it affects.

| Signal | Example | Effect |
|--------|---------|--------|
| Blocker | "blocked on", "can't proceed until" | Candidate for focus pick 1 |
| Deadline change | "extended to Friday", "need this by EOD" | Re-rank deadline items |
| Decision | "approved", "let's go with B" | May close or change an issue |
| New request | "can you also...", "we need..." | Suggest a new issue |
| Reschedule | "moving to 2pm", "class canceled" | Correct the agenda |
| Incident | "prod is down", "build is red" | Immediate attention |

### 4. Reconcile git with issues

1. Scan commits from the last `D = max(ceil(N/24), stale_days)` days for refs, not
   only the run window, so stale and active can be told apart:
   `git log --all --no-merges --since="$D days ago" --pretty=format:'%h|%aI|%D|%s'`.
   "In window" below still means the last `N` hours.
2. Extract issue refs from commit subjects: `#123`, `owner/repo#123`, closing
   keywords (`fixes #123`, `closes #123`), plus `issue_pattern` matches.
3. Look up each ref against the repo's `repos[].github`
   (`gh issue view N --repo R --json state,title,assignees,updatedAt`).
   A ref that does not resolve is noted "not found", not guessed.
4. Apply these rules. If an issue matches several rows, use the first
   matching row of the table.

| Condition | Flag | Shown as |
|-----------|------|----------|
| Open issue, commits reference it in window | `active` | In progress |
| Closing keyword in a commit on the default branch, issue still open | `close?` | Suggestion: close it |
| Open and assigned to me, no commits or updates for `stale_days` | `stale` | Suggestion: review or unassign |
| Closed issue still referenced by new commits | `post-close` | FYI |
| Commit with no ref, 2+ meaningful words overlap an open issue title | `maybe` | FYI, low confidence |
| Commits on no remote | `local` | Reminder: N unpushed commits on `branch` |
| Branch with no upstream | `local` | Reminder: N commits never pushed on `branch` |
| Uncommitted changes | `local` | Reminder: uncommitted changes (git can't date them; don't guess age) |

For the keyword match, lowercase and split on punctuation, and drop stop words
(a, an, the, fix, add, update, remove, refactor, chore, feat, docs, test,
wip). Never treat a keyword match as certain.

### 5. Pick three focus items

Fill exactly three slots, first match wins per slot, no duplicates:

1. **Unblock / urgent**, checked in this priority order: incidents, blockers
   I can clear, review requests blocking someone else, failing CI on my PR,
   anything overdue, anything due today.
2. **Deadline:** next nearest deadline (assignment, exam, milestone, due
   issue) within 72h, or prep for a meeting/class in the next 24h.
3. **Momentum:** the most valuable in-progress or stale item, or the oldest
   waiting review.

Fallback if a slot stays empty: oldest open item assigned to me. Each pick
names a concrete action, its source, and one line of "why now".

### 6. Verify before writing

Run this checklist in your own reasoning; only skipped sources reach the output:

- Every enabled source is either gathered or listed under Skipped with a reason
- Every item in "Do today" has a source link or reference
- No item appears in two sections
- Suggestions are phrased as suggestions; nothing was executed

### 7. Write the briefing

- Markdown to `<output.dir>/YYYY-MM-DD.md` (overwrite same-day runs), and
  print it in the reply when `output.stdout` is true.
- HTML when requested: `<output.dir>/YYYY-MM-DD.html`, following
  `references/html-output.md`.
- Only after the file is written, update `<output.dir>/.state.json` with
  `last_run` (ISO 8601). A failed run must not advance the window.
- Create `output.dir` if missing. If config points it inside a repo and it is
  not ignored, suggest adding it to `.gitignore`; don't edit `.gitignore`
  yourself.

## Output template

Keep it under ~40 lines. Omit any empty section. Use links wherever a source
gives a URL.

```markdown
# Briefing: Wed 19 Nov

**Focus**
1. Fix failing CI on [repo#42](url): blocks merge before Thursday review
2. Submit Problem Set 6 (Algorithms): due today 11:59pm
3. Review [repo#57](url) from Sam: waiting 3 days

**Today**
- 09:00-10:30 Lecture: Distributed Systems
- 14:00 Project sync (prep: read repo#51 thread)
- All day: Hackathon signup closes

**Do today**
- Reply to Prof. Lee re: extension (email, Action)
- Assignment: Lab 4 writeup, due tomorrow

**Code**
- 6 commits since yesterday; repo#51 active
- Suggest: close repo#48 (fixed by `a1b2c3d`, still open)
- Stale: repo#33 (no activity 19 days)
- Local: 2 unpushed commits on `feat/cache` in project-x

**Inbox:** 3 action, 1 reply, 12 FYI, 20 automated

Skipped: chat (no server configured) · LMS (run your Canvas MCP setup to re-authenticate)
```

## Quick reference

| Need | Command / tool |
|------|----------------|
| Today's events | `gws calendar +agenda --today` |
| Next few days | `gws calendar +agenda --days 3` |
| Unread triage | `gws gmail +triage --query '...'` |
| Google auth | user runs `gws auth login` |
| Reviews requested | `gh search prs --review-requested=@me --state=open` |
| My open PRs + CI | `gh pr list --author @me --json statusCheckRollup,reviewDecision` |
| My issues | `gh search issues --assignee=@me --state=open` |
| GitHub auth | user runs `gh auth login` |
| Commits in window | `git log --all --no-merges --since="$N hours ago"` |
| Unpushed / uncommitted | `git log --oneline --branches --not --remotes`, `git status --porcelain --branch` |
| Repo on GitHub | `repos[].github`, else `git remote get-url origin` |
| Default branch | `git symbolic-ref --short refs/remotes/origin/HEAD` (fallbacks in step 2) |
| Course deadlines | LMS MCP: upcoming assignments, to-do items, announcements |

## Common mistakes

| Mistake | Fix |
|---------|-----|
| Calling any write tool (send, reply, post, mark read, close issue, create event) | Read-only. LMS and chat servers expose write tools too; never call them. Changes go under "Suggest". |
| Asking the user for a token or password | Tell them the login command and skip the source. |
| Suggesting `gh auth login` when the network is down | Mark the source "unreachable"; login won't help. |
| Treating any `list_calendar_events`-style tool as Google Calendar | Detect by the `gws` binary or a server clearly named for Google Calendar or Gmail. |
| `git log '@{u}..'` or `date -v` | Exits 128 without an upstream / macOS-only. Use `--branches --not --remotes` and `--since="N hours ago"`. |
| Writing briefings into a repo by default | Default `output.dir` is outside any project; email subjects stay out of git. |
| Silently dropping a failed source | One line under Skipped, with the reason or fix command. |
| Dumping every email and issue | Triage to actions; counts for the rest; cap at `max_items`. |
| Calendar-week windows ("this week") on a Monday | Use rolling windows (`--days N`, `since last run`). |
| Advancing `last_run` before the file is written | Write the briefing first, then the state file. |
| Treating keyword matches as links between commits and issues | Mark them "maybe"; only explicit refs count. |
| SHA-range logs (`old..HEAD`) | Break after a rebase or force push; use `--since` on a timestamp. |
| Personal events in a briefing meant for sharing | If the user says it will be shared, drop `personal` events. |
| Hardcoded home paths or tool locations | Use `command -v`, `~` expansion, and config. |
| Fancy formatting that slows reading | Short lines, one fact each, links over prose. |
