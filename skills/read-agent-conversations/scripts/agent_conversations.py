#!/usr/bin/env python3
"""Search and dump local Claude Code, Codex, Copilot, and Antigravity history."""

from __future__ import annotations

import argparse
import datetime as dt
import glob
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


HOME = Path.home()
SOURCES = ["claude", "codex", "copilot", "antigravity"]


def configured_root(environment_name: str, default: Path) -> Path:
    value = os.environ.get(environment_name)
    return Path(value).expanduser() if value else default


def default_vscode_roots() -> list[Path]:
    """Candidate VS Code `User` directories across platforms and distributions."""
    value = os.environ.get("AGENT_CONVERSATIONS_VSCODE_ROOT")
    if value:
        return [Path(part).expanduser() for part in value.split(os.pathsep) if part]

    bases: list[Path] = []
    if sys.platform == "darwin":
        bases.append(HOME / "Library" / "Application Support")
    elif sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        if appdata:
            bases.append(Path(appdata))
    else:
        bases.append(configured_root("XDG_CONFIG_HOME", HOME / ".config"))

    products = ["Code", "Code - Insiders", "VSCodium", "Cursor", "Windsurf"]
    return [base / product / "User" for base in bases for product in products]


CODEX_ROOT = configured_root("AGENT_CONVERSATIONS_CODEX_ROOT", HOME / ".codex")
CLAUDE_ROOT = configured_root("AGENT_CONVERSATIONS_CLAUDE_ROOT", HOME / ".claude")
COPILOT_ROOT = configured_root("AGENT_CONVERSATIONS_COPILOT_ROOT", HOME / ".copilot")
ANTIGRAVITY_ROOT = configured_root(
    "AGENT_CONVERSATIONS_ANTIGRAVITY_ROOT", HOME / ".gemini" / "antigravity"
)
VSCODE_ROOTS = default_vscode_roots()
PRINTABLE_RE = re.compile(rb"[ -~]{4,}")
WORD_RE = re.compile(r"[a-z0-9_./:-]+")
COPILOT_CONTEXT_RE = re.compile(r"<(?:reminder|attachments|environment_context)>")


@dataclass
class Record:
    source: str
    ident: str
    title: str
    path: Path
    updated: str
    text: str
    flavor: str = ""


def read_text(path: Path, limit_bytes: int | None = None) -> str:
    try:
        if limit_bytes is None:
            return path.read_text(encoding="utf-8", errors="replace")
        with path.open("rb") as f:
            return f.read(limit_bytes).decode("utf-8", errors="replace")
    except OSError:
        return ""


def file_mtime_iso(path: Path) -> str:
    try:
        return dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds")
    except OSError:
        return ""


def load_codex_index() -> dict[str, dict[str, str]]:
    index: dict[str, dict[str, str]] = {}
    path = CODEX_ROOT / "session_index.jsonl"
    if not path.exists():
        return index
    for line in read_text(path).splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        ident = item.get("id")
        if ident:
            index[ident] = {
                "title": item.get("thread_name") or "",
                "updated": item.get("updated_at") or "",
            }
    return index


def text_from_codex_payload(payload: object) -> str:
    if isinstance(payload, str):
        return payload
    if not isinstance(payload, dict):
        return ""

    parts: list[str] = []
    if payload.get("type") == "message":
        # Codex stores packed user context as response_item messages. The actual
        # human turns are also present as event_msg/user_message records, so skip
        # these to keep search results focused on conversation substance.
        if payload.get("role") == "user":
            return ""
        content = payload.get("content")
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") in {"input_text", "output_text"}:
                    parts.append(str(block.get("text", "")))
        elif content:
            parts.append(str(content))
    elif payload.get("type") == "user_message":
        message = str(payload.get("message", ""))
        if "<environment_context>" not in message and "<permissions instructions>" not in message:
            parts.append(message)
    elif payload.get("type") in {"assistant_message", "final", "commentary"}:
        parts.append(str(payload.get("message") or payload.get("text") or ""))
    text = "\n".join(p for p in parts if p)
    bootstrap_markers = [
        "<skills_instructions>",
        "<permissions instructions>",
        "<environment_context>",
        "### Available skills",
        "### Projectless Chat",
    ]
    if any(marker in text for marker in bootstrap_markers):
        return ""
    return text


def parse_codex_session(path: Path, index: dict[str, dict[str, str]]) -> Record:
    ident = path.stem.replace("rollout-", "")
    title = ""
    updated = file_mtime_iso(path)
    parts: list[str] = []

    for line in read_text(path).splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        timestamp = item.get("timestamp") or ""
        if timestamp:
            updated = max(updated, timestamp)
        if item.get("type") == "session_meta":
            meta = item.get("payload") or {}
            if isinstance(meta, dict):
                ident = meta.get("session_id") or meta.get("id") or ident
                if meta.get("cwd"):
                    parts.append(f"cwd: {meta.get('cwd')}")
        payload_text = text_from_codex_payload(item.get("payload"))
        if payload_text:
            parts.append(payload_text)

    meta = index.get(ident, {})
    title = meta.get("title") or title
    updated = meta.get("updated") or updated
    if not title:
        title = first_nonempty_line(parts) or path.name
    return Record("codex", ident, title, path, updated, "\n\n".join(parts))


def iter_codex_records() -> Iterable[Record]:
    index = load_codex_index()
    seen: set[Path] = set()
    patterns = [
        CODEX_ROOT / "sessions" / "**" / "*.jsonl",
        CODEX_ROOT / "archived_sessions" / "*.jsonl",
    ]
    for pattern in patterns:
        for filename in glob.glob(str(pattern), recursive=True):
            path = Path(filename)
            if path in seen:
                continue
            seen.add(path)
            yield parse_codex_session(path, index)


def text_from_claude_message(message: object) -> str:
    if isinstance(message, str):
        return message
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    parts: list[str] = []
    for block in content:
        if isinstance(block, str):
            parts.append(block)
        elif isinstance(block, dict) and block.get("type") == "text":
            parts.append(str(block.get("text") or ""))
    return "\n".join(part for part in parts if part)


def parse_claude_session(path: Path) -> Record:
    ident = path.stem
    title = ""
    updated = file_mtime_iso(path)
    parts: list[str] = []

    for line in read_text(path).splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        ident = str(item.get("sessionId") or ident)
        timestamp = str(item.get("timestamp") or "")
        if timestamp:
            updated = max(updated, timestamp)
        if item.get("type") == "custom-title" and item.get("customTitle"):
            title = str(item["customTitle"])
        if item.get("cwd") and not parts:
            parts.append(f"cwd: {item['cwd']}")
        if item.get("type") not in {"user", "assistant"}:
            continue
        text = text_from_claude_message(item.get("message"))
        if text.strip():
            role = "User" if item.get("type") == "user" else "Assistant"
            parts.append(f"{role}: {text.strip()}")

    if not title:
        user_parts = [part.removeprefix("User: ") for part in parts if part.startswith("User: ")]
        title = first_nonempty_line(user_parts) or path.name
    return Record("claude", ident, title, path, updated, "\n\n".join(parts))


def iter_claude_records() -> Iterable[Record]:
    projects_root = CLAUDE_ROOT / "projects"
    if not projects_root.exists():
        return
    for path in projects_root.glob("**/*.jsonl"):
        yield parse_claude_session(path)


def open_sqlite_readonly(path: Path) -> sqlite3.Connection | None:
    """Open a SQLite store without mutating it, tolerating a live -wal sidecar."""
    try:
        return sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error:
        pass
    try:
        scratch = Path(tempfile.mkdtemp(prefix="agent-conversations-"))
        for suffix in ["", "-wal", "-shm"]:
            sidecar = Path(str(path) + suffix)
            if sidecar.exists():
                shutil.copy2(sidecar, scratch / sidecar.name)
        return sqlite3.connect(str(scratch / path.name))
    except (OSError, sqlite3.Error):
        return None


def parse_simple_yaml(path: Path) -> dict[str, str]:
    """Read the flat `key: value` workspace descriptors Copilot CLI writes."""
    values: dict[str, str] = {}
    for line in read_text(path).splitlines():
        if line.startswith((" ", "\t", "#")) or ":" not in line:
            continue
        key, _, value = line.partition(":")
        values[key.strip()] = value.strip().strip("'\"")
    return values


def text_from_copilot_event(event: object) -> str:
    if not isinstance(event, dict):
        return ""
    data = event.get("data")
    if not isinstance(data, dict):
        return ""
    kind = event.get("type")
    if kind == "user.message":
        # The CLI packs editor/browser context into the same field; keep the ask.
        content = COPILOT_CONTEXT_RE.split(str(data.get("content") or ""), maxsplit=1)[0].strip()
        return f"User: {content}" if content else ""
    if kind == "assistant.message":
        parts = [str(data.get("content") or "").strip()]
        for request in data.get("toolRequests") or []:
            if isinstance(request, dict) and request.get("name"):
                parts.append(f"[tool:{request['name']}]")
        body = "\n".join(part for part in parts if part)
        return f"Assistant: {body}" if body else ""
    return ""


def copilot_cli_event_text(ident: str) -> str:
    path = COPILOT_ROOT / "session-state" / ident / "events.jsonl"
    if not path.exists():
        return ""
    parts: list[str] = []
    for line in read_text(path).splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        text = text_from_copilot_event(event)
        if text:
            parts.append(text)
    return "\n\n".join(parts)


def load_copilot_cli_sessions() -> dict[str, dict[str, str]]:
    """Session metadata and turns from the Copilot CLI SQLite store."""
    sessions: dict[str, dict[str, str]] = {}
    db_path = COPILOT_ROOT / "session-store.db"
    if not db_path.exists():
        return sessions
    conn = open_sqlite_readonly(db_path)
    if conn is None:
        return sessions
    try:
        cursor = conn.cursor()
        cursor.execute("select id, cwd, repository, branch, summary, updated_at from sessions")
        for ident, cwd, repository, branch, summary, updated in cursor.fetchall():
            sessions[str(ident)] = {
                "cwd": cwd or "",
                "repository": repository or "",
                "branch": branch or "",
                "title": summary or "",
                "updated": updated or "",
                "turns": "",
            }
        cursor.execute(
            "select session_id, user_message, assistant_response from turns order by session_id, turn_index"
        )
        turns: dict[str, list[str]] = {}
        for session_id, user_message, assistant_response in cursor.fetchall():
            bucket = turns.setdefault(str(session_id), [])
            if user_message:
                bucket.append(f"User: {str(user_message).strip()}")
            if assistant_response:
                bucket.append(f"Assistant: {str(assistant_response).strip()}")
        for ident, bucket in turns.items():
            sessions.setdefault(ident, {"cwd": "", "repository": "", "branch": "", "title": "", "updated": ""})
            sessions[ident]["turns"] = "\n\n".join(bucket)
    except sqlite3.Error:
        return sessions
    finally:
        conn.close()
    return sessions


def iter_copilot_cli_records() -> Iterable[Record]:
    state_root = COPILOT_ROOT / "session-state"
    sessions = load_copilot_cli_sessions()
    idents = set(sessions)
    if state_root.exists():
        idents.update(path.name for path in state_root.iterdir() if path.is_dir())

    for ident in sorted(idents):
        meta = dict(sessions.get(ident, {}))
        session_dir = state_root / ident
        workspace = parse_simple_yaml(session_dir / "workspace.yaml")
        for key, source_key in [("cwd", "cwd"), ("repository", "repository"), ("branch", "branch")]:
            if not meta.get(key):
                meta[key] = workspace.get(source_key, "")
        title = meta.get("title") or workspace.get("summary", "")
        updated = meta.get("updated") or workspace.get("updated_at", "")

        header = [f"{key}: {meta[key]}" for key in ["cwd", "repository", "branch"] if meta.get(key)]
        body = meta.get("turns") or copilot_cli_event_text(ident)
        text_parts = [part for part in ["\n".join(header), body] if part]
        if not text_parts:
            continue

        path = session_dir if session_dir.exists() else COPILOT_ROOT / "session-store.db"
        if not updated:
            updated = file_mtime_iso(path)
        if not title:
            title = first_nonempty_line([body.replace("User: ", "", 1)]) or ident
        yield Record("copilot", ident, title, path, updated, "\n\n".join(text_parts), "cli")


def replay_vscode_chat(path: Path) -> dict:
    """Rebuild a VS Code chat session from its append-only kind 0/1/2 journal."""
    state: dict = {}
    for line in read_text(path).splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict):
            continue
        kind = item.get("kind")
        if kind == 0:
            state = item.get("v") if isinstance(item.get("v"), dict) else {}
            continue
        keys = item.get("k")
        if not isinstance(keys, list) or not keys or not isinstance(state, dict):
            continue
        cursor: object = state
        for segment in keys[:-1]:
            if isinstance(cursor, dict):
                cursor = cursor.setdefault(segment, {})
            elif isinstance(cursor, list) and isinstance(segment, int) and segment < len(cursor):
                cursor = cursor[segment]
            else:
                cursor = None
                break
        if not isinstance(cursor, dict):
            continue
        if kind == 1:
            cursor[keys[-1]] = item.get("v")
        elif kind == 2:
            values = item.get("v")
            target = cursor.setdefault(keys[-1], [])
            if isinstance(target, list) and isinstance(values, list):
                target.extend(values)
    return state


def markdown_value(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        inner = value.get("value")
        if isinstance(inner, str):
            return inner
    return ""


def text_from_vscode_response(response: object) -> str:
    parts: list[str] = []
    for part in response or []:
        if not isinstance(part, dict):
            continue
        kind = part.get("kind")
        if kind in {None, "markdownContent"}:
            body = markdown_value(part.get("value"))
            if body:
                parts.append(body)
        elif kind == "thinking":
            body = markdown_value(part.get("value"))
            if body:
                parts.append(f"[thinking] {body}")
        elif kind == "toolInvocationSerialized":
            label = markdown_value(part.get("invocationMessage"))
            parts.append(f"[tool:{part.get('toolId') or 'unknown'}] {label}".rstrip())
        elif kind == "textEditGroup":
            uri = part.get("uri")
            if isinstance(uri, dict) and uri.get("path"):
                parts.append(f"[edit] {uri['path']}")
    return "\n".join(part for part in parts if part)


def vscode_workspace_folder(path: Path) -> str:
    """Map `workspaceStorage/<hash>/chatSessions/<id>.jsonl` back to its project."""
    descriptor = path.parent.parent / "workspace.json"
    if not descriptor.exists():
        return ""
    try:
        data = json.loads(read_text(descriptor))
    except json.JSONDecodeError:
        return ""
    uri = data.get("folder") or data.get("workspace") or ""
    return str(uri).removeprefix("file://")


def vscode_chat_turns(state: dict) -> list[tuple[str, str, str]]:
    turns: list[tuple[str, str, str]] = []
    for request in state.get("requests") or []:
        if not isinstance(request, dict):
            continue
        timestamp = request.get("timestamp")
        when = ""
        if isinstance(timestamp, (int, float)):
            when = dt.datetime.fromtimestamp(timestamp / 1000).isoformat(timespec="seconds")
        message = request.get("message")
        prompt = message.get("text") if isinstance(message, dict) else markdown_value(message)
        turns.append((when, str(prompt or "").strip(), text_from_vscode_response(request.get("response"))))
    return turns


def parse_vscode_chat_session(path: Path) -> Record | None:
    state = replay_vscode_chat(path)
    turns = vscode_chat_turns(state)
    if not turns:
        return None

    ident = str(state.get("sessionId") or path.stem)
    parts: list[str] = []
    folder = vscode_workspace_folder(path)
    if folder:
        parts.append(f"cwd: {folder}")
    for _, prompt, response in turns:
        if prompt:
            parts.append(f"User: {prompt}")
        if response:
            parts.append(f"Assistant: {response}")

    updated = file_mtime_iso(path)
    last = [when for when, _, _ in turns if when]
    if last:
        updated = max(updated, last[-1])
    title = str(state.get("customTitle") or "").strip()
    if not title:
        title = first_nonempty_line([prompt for _, prompt, _ in turns if prompt]) or path.stem
    return Record("copilot", ident, title, path, updated, "\n\n".join(parts), "vscode")


def iter_vscode_chat_records() -> Iterable[Record]:
    seen: set[Path] = set()
    for root in VSCODE_ROOTS:
        if not root.exists():
            continue
        patterns = [
            root / "workspaceStorage" / "*" / "chatSessions" / "*.json*",
            root / "emptyWindowChatSessions" / "*.json*",
        ]
        for pattern in patterns:
            for filename in sorted(glob.glob(str(pattern))):
                path = Path(filename)
                if path in seen:
                    continue
                seen.add(path)
                record = parse_vscode_chat_session(path)
                if record:
                    yield record


def iter_copilot_records() -> Iterable[Record]:
    yield from iter_copilot_cli_records()
    yield from iter_vscode_chat_records()


def extract_printable_strings(data: bytes | None) -> list[str]:
    if not data:
        return []
    strings = []
    for raw in PRINTABLE_RE.findall(data):
        text = raw.decode("utf-8", errors="ignore").strip()
        if len(text) >= 4:
            strings.append(text)
    return strings


def antigravity_brain_text(ident: str) -> tuple[str, str]:
    brain_dir = ANTIGRAVITY_ROOT / "brain" / ident
    if not brain_dir.exists():
        return "", ""

    parts: list[str] = []
    title = ""
    for path in sorted(brain_dir.glob("*.md")):
        text = read_text(path)
        if text.strip():
            parts.append(f"# {path.name}\n\n{text.strip()}")
            if not title and path.name == "task.md":
                title = first_nonempty_line([text]) or ""
        meta_path = path.with_suffix(path.suffix + ".metadata.json")
        if meta_path.exists():
            try:
                meta = json.loads(read_text(meta_path))
            except json.JSONDecodeError:
                meta = {}
            summary = meta.get("summary")
            if summary and not title:
                title = str(summary)
    return title, "\n\n".join(parts)


def parse_antigravity_db(path: Path) -> str:
    uri = f"file:{path}?mode=ro&immutable=1"
    parts: list[str] = []
    try:
        conn = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return ""
    try:
        cursor = conn.cursor()
        cursor.execute("select idx, metadata, task_details, step_payload from steps order by idx")
        for idx, metadata, task_details, step_payload in cursor.fetchall():
            strings = []
            strings.extend(extract_printable_strings(metadata))
            strings.extend(extract_printable_strings(task_details))
            strings.extend(extract_printable_strings(step_payload))
            cleaned = unique_clean_strings(strings)
            if cleaned:
                parts.append(f"## step {idx}\n" + "\n".join(cleaned[:30]))
    except sqlite3.Error:
        return ""
    finally:
        conn.close()
    return "\n\n".join(parts)


def iter_antigravity_records() -> Iterable[Record]:
    conv_dir = ANTIGRAVITY_ROOT / "conversations"
    ids: set[str] = set()
    if conv_dir.exists():
        ids.update(path.stem for path in conv_dir.glob("*.db"))
        ids.update(path.stem for path in conv_dir.glob("*.pb"))
    brain_dir = ANTIGRAVITY_ROOT / "brain"
    if brain_dir.exists():
        ids.update(path.name for path in brain_dir.iterdir() if path.is_dir())

    for ident in sorted(ids):
        db_path = conv_dir / f"{ident}.db"
        pb_path = conv_dir / f"{ident}.pb"
        path = db_path if db_path.exists() else pb_path
        title, brain_text = antigravity_brain_text(ident)
        db_text = parse_antigravity_db(db_path) if db_path.exists() else read_text(pb_path, 1_000_000)
        text_parts = [part for part in [brain_text, db_text] if part]
        if not text_parts:
            continue
        if not title:
            title = first_nonempty_line(text_parts) or ident
        updated = file_mtime_iso(path) or file_mtime_iso(ANTIGRAVITY_ROOT / "brain" / ident)
        yield Record("antigravity", ident, title, path, updated, "\n\n".join(text_parts))


def first_nonempty_line(parts: Iterable[str]) -> str:
    for part in parts:
        for line in part.splitlines():
            stripped = line.strip(" -#`\t")
            if stripped:
                return stripped[:160]
    return ""


def unique_clean_strings(strings: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for text in strings:
        clean = " ".join(text.split())
        if len(clean) < 4:
            continue
        if len(clean) > 700:
            clean = clean[:700] + "..."
        key = clean.lower()
        if key not in seen:
            seen.add(key)
            result.append(clean)
    return result


def tokenize(query: str) -> list[str]:
    return [tok for tok in WORD_RE.findall(query.lower()) if len(tok) > 1]


def score(record: Record, tokens: list[str]) -> int:
    if not tokens:
        return 1
    hay_title = record.title.lower()
    hay_id = record.ident.lower()
    hay_path = str(record.path).lower()
    hay_text = record.text.lower()
    total = 0
    for token in tokens:
        if token in hay_id:
            total += 20
        if token in hay_title:
            total += 15
        if token in hay_path:
            total += 8
        total += min(hay_text.count(token), 20)
    return total


def snippet(record: Record, tokens: list[str], width: int = 600) -> str:
    text = " ".join(record.text.split())
    if not text:
        return ""
    lowered = text.lower()
    pos = -1
    for token in tokens:
        pos = lowered.find(token)
        if pos >= 0:
            break
    if pos < 0:
        pos = 0
    start = max(0, pos - width // 3)
    end = min(len(text), start + width)
    out = text[start:end]
    if start:
        out = "..." + out
    if end < len(text):
        out += "..."
    return out


def iter_records(source: str) -> Iterable[Record]:
    if source in {"all", "claude"}:
        yield from iter_claude_records()
    if source in {"all", "codex"}:
        yield from iter_codex_records()
    if source in {"all", "copilot"}:
        yield from iter_copilot_records()
    if source in {"all", "antigravity"}:
        yield from iter_antigravity_records()


def find_record(ref: str) -> Record | None:
    source = "all"
    ident = ref
    if ":" in ref:
        candidate_source, candidate_ident = ref.split(":", 1)
        if candidate_source in SOURCES:
            source, ident = candidate_source, candidate_ident
    ident_path = Path(ident).expanduser()
    for record in iter_records(source):
        if ident == record.ident or ident == record.path.name or ident_path == record.path:
            return record
        if ident in str(record.path):
            return record
    return None


def dump_record(ref: str) -> int:
    record = find_record(ref)
    if not record:
        print(f"No conversation found for {ref}", file=sys.stderr)
        return 1
    print(f"# {record.source}: {record.title}")
    print()
    print(f"- id: {record.ident}")
    print(f"- updated: {record.updated}")
    print(f"- path: {record.path}")
    print()
    if record.source == "codex":
        dump_codex_transcript(record.path)
    elif record.source == "claude":
        dump_claude_transcript(record.path)
    elif record.source == "copilot" and record.flavor == "vscode":
        dump_vscode_chat_transcript(record.path)
    else:
        print(record.text)
    return 0


def dump_vscode_chat_transcript(path: Path) -> None:
    for when, prompt, response in vscode_chat_turns(replay_vscode_chat(path)):
        if prompt:
            print(f"## User {when}".rstrip())
            print()
            print(prompt)
            print()
        if response:
            print(f"## Assistant {when}".rstrip())
            print()
            print(response)
            print()


def dump_codex_transcript(path: Path) -> None:
    turns: list[tuple[str, str, str]] = []
    for line in read_text(path).splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        timestamp = item.get("timestamp") or ""
        payload = item.get("payload") or {}
        role = ""
        text = ""
        if item.get("type") == "response_item" and isinstance(payload, dict) and payload.get("type") == "message":
            role = str(payload.get("role") or "assistant")
            text = text_from_codex_payload(payload)
        elif item.get("type") == "event_msg" and isinstance(payload, dict) and payload.get("type") == "user_message":
            role = "user"
            text = str(payload.get("message") or "")
        if text.strip() and role not in {"system", "developer"}:
            turns.append((timestamp, role, text.strip()))

    last: tuple[str, str] | None = None
    for timestamp, role, text in sorted(turns, key=lambda item: item[0]):
        key = (role, text)
        if key == last:
            continue
        last = key
        label = "User" if role == "user" else "Assistant"
        print(f"## {label} {timestamp}".rstrip())
        print()
        print(text)
        print()


def dump_claude_transcript(path: Path) -> None:
    last: tuple[str, str] | None = None
    for line in read_text(path).splitlines():
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(item, dict) or item.get("type") not in {"user", "assistant"}:
            continue
        role = "User" if item.get("type") == "user" else "Assistant"
        body = text_from_claude_message(item.get("message")).strip()
        if not body or (role, body) == last:
            continue
        last = (role, body)
        timestamp = str(item.get("timestamp") or "")
        print(f"## {role} {timestamp}".rstrip())
        print()
        print(body)
        print()


def print_search(args: argparse.Namespace) -> int:
    query = " ".join(args.query).strip()
    tokens = tokenize(query)
    rows: list[tuple[int, Record]] = []
    for record in iter_records(args.source):
        value = score(record, tokens)
        if args.recent or value > 0:
            rows.append((value, record))

    rows.sort(key=lambda item: (item[0], item[1].updated), reverse=True)
    rows = rows[: args.limit]
    if not rows:
        print("No matching conversations found.")
        return 0

    for rank, (value, record) in enumerate(rows, 1):
        print(f"## {rank}. {record.source}:{record.ident}")
        print(f"title: {record.title}")
        print(f"updated: {record.updated}")
        print(f"path: {record.path}")
        if tokens:
            print(f"score: {value}")
            print()
            print(snippet(record, tokens))
        else:
            print()
            print(snippet(record, [], 360))
        print()
    return 0


def main(argv: list[str]) -> int:
    global CLAUDE_ROOT, CODEX_ROOT, COPILOT_ROOT, ANTIGRAVITY_ROOT, VSCODE_ROOTS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", nargs="*", help="search terms")
    parser.add_argument("--source", choices=["all", *SOURCES], default="all")
    parser.add_argument("--limit", type=int, default=8)
    parser.add_argument("--recent", action="store_true", help="list recent records even without a query")
    parser.add_argument(
        "--dump", help="dump claude:<id>, codex:<id>, copilot:<id>, antigravity:<id>, or a path"
    )
    parser.add_argument("--claude-root", type=Path, default=CLAUDE_ROOT, help="Claude configuration root")
    parser.add_argument("--codex-root", type=Path, default=CODEX_ROOT, help="Codex configuration root")
    parser.add_argument(
        "--copilot-root", type=Path, default=COPILOT_ROOT, help="Copilot CLI configuration root"
    )
    parser.add_argument(
        "--vscode-root",
        type=Path,
        action="append",
        help="VS Code User directory holding Copilot Chat sessions (repeatable)",
    )
    parser.add_argument(
        "--antigravity-root", type=Path, default=ANTIGRAVITY_ROOT, help="Antigravity configuration root"
    )
    args = parser.parse_args(argv)

    CLAUDE_ROOT = args.claude_root.expanduser()
    CODEX_ROOT = args.codex_root.expanduser()
    COPILOT_ROOT = args.copilot_root.expanduser()
    ANTIGRAVITY_ROOT = args.antigravity_root.expanduser()
    if args.vscode_root:
        VSCODE_ROOTS = [root.expanduser() for root in args.vscode_root]

    if args.dump:
        return dump_record(args.dump)
    if not args.query:
        args.recent = True
    return print_search(args)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
