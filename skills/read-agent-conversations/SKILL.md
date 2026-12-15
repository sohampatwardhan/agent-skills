---
name: read-agent-conversations
description: Read and synthesize local conversation history across supported agent tools without assuming the host agent, operating system, shell, skill installation root, or conversation-store location. Use when an agent needs to recover context from another agent, find a prior thread, continue earlier work, summarize previous chats, inspect agent history, or search cross-agent conversations from Claude Code, Codex, GitHub Copilot, or Google Antigravity.
license: MIT
metadata:
  version: "1.0.0"
---

# Read Agent Conversations

Use this skill to recover useful context from previous Claude Code, Codex, GitHub Copilot, and Antigravity work before answering or implementing. Do not assume the current agent owns the conversation, the skill is installed under that agent's configuration directory, or a particular shell or operating system is available.

## Start Here

Resolve the directory containing this loaded `SKILL.md`, then invoke its sibling `scripts/agent_conversations.py` with an available Python 3 interpreter. Use the resolved absolute path; never reconstruct the path from the current agent's name or a fixed home-directory convention.

```text
<python-3-interpreter> <resolved-skill-directory>/scripts/agent_conversations.py <topic-or-search-terms>
```

If the user did not provide specific search terms, list recent conversations:

```text
<python-3-interpreter> <resolved-skill-directory>/scripts/agent_conversations.py --recent --limit 12
```

For a fuller transcript or artifact dump after identifying a promising result:

```text
<python-3-interpreter> <resolved-skill-directory>/scripts/agent_conversations.py --dump claude:<session-id-or-path>
<python-3-interpreter> <resolved-skill-directory>/scripts/agent_conversations.py --dump codex:<session-id-or-path>
<python-3-interpreter> <resolved-skill-directory>/scripts/agent_conversations.py --dump copilot:<session-id-or-path>
<python-3-interpreter> <resolved-skill-directory>/scripts/agent_conversations.py --dump antigravity:<conversation-id-or-path>
```

Use `--source claude`, `--source codex`, `--source copilot`, or `--source antigravity` to restrict a search. Omit it to search all supported agents.

## Sources

Auto-detect these default local stores when present:

- Claude Code: `~/.claude/projects/**/*.jsonl`
- Codex: `~/.codex/session_index.jsonl`, `~/.codex/sessions/**/*.jsonl`, and `~/.codex/archived_sessions/*.jsonl`
- GitHub Copilot CLI: `~/.copilot/session-store.db` and `~/.copilot/session-state/<session-id>/{workspace.yaml,events.jsonl}`
- GitHub Copilot Chat in VS Code: `<vscode-user-dir>/workspaceStorage/<hash>/chatSessions/*.jsonl` and `<vscode-user-dir>/emptyWindowChatSessions/*.jsonl`, where `<vscode-user-dir>` is the platform `User` directory for Code, Code - Insiders, VSCodium, Cursor, or Windsurf
- Antigravity: `~/.gemini/antigravity/conversations/*.db` and `~/.gemini/antigravity/brain/<conversation-id>/*.md`

Override nonstandard locations with `--claude-root`, `--codex-root`, `--copilot-root`, `--vscode-root` (repeatable, points at a VS Code `User` directory), or `--antigravity-root`. Prefer explicit arguments because they work consistently across shells and operating systems. The equivalent environment variables are `AGENT_CONVERSATIONS_CLAUDE_ROOT`, `AGENT_CONVERSATIONS_CODEX_ROOT`, `AGENT_CONVERSATIONS_COPILOT_ROOT`, `AGENT_CONVERSATIONS_VSCODE_ROOT` (path-separator delimited), and `AGENT_CONVERSATIONS_ANTIGRAVITY_ROOT`.

Both Copilot stores report under `--source copilot`. A Copilot Chat session recorded inside VS Code carries its project via the sibling `workspace.json`, so searching by repository name finds it.

Treat these files as read-only. Do not edit, move, or delete conversation stores.

## Workflow

1. Search broadly with the user's topic, project name, error text, file path, or thread title.
2. Inspect the top candidates across all sources and prefer conversations with direct user requests, task files, plans, or final summaries.
3. Dump the best candidate when the snippet is not enough.
4. Distinguish transcript text, generated artifacts, tool output, and your own inference.
5. Cite local provenance in the answer: source, conversation/session id, path, and timestamp when available.
6. If the helper reports an unreadable or blob-heavy Antigravity record, use brain markdown artifacts first, then DB string excerpts as supporting evidence.
7. A Copilot result is either a CLI session or a VS Code Copilot Chat session; say which one, since only the VS Code store keeps the full request-by-request transcript.

## Safety

- Do not expose secrets, credentials, tokens, or private personal data found in history. Summarize sensitive context instead.
- Do not assume old context is still true. Verify current files, docs, tickets, or commands before acting on stale implementation details.
- If a user asks for "the previous conversation" without enough detail, search recent conversations first and state which candidate you used.
