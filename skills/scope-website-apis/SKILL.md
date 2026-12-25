---
name: scope-website-apis
description: Use this when scoping out, cataloging, or documenting the API endpoints of a website or service from public docs, specs, and open-source clients.
license: MIT
metadata:
  version: "1.1.0"
---

# Scope Website APIs

Use this workflow to catalog and document the API endpoints of a website or service cleanly, starting from official sources and open-source clients.

## Ground rules

- Prefer official APIs, official developer documentation, and published machine-readable specs. Do not scrape websites or bypass authentication or access controls.
- Do not sign in to a user's account, run write or delete calls, or change live data unless the user explicitly asks.
- Never print, log, commit, or paste API keys, tokens, cookies, or credentials into chat, files, or skills.

## Steps

1. **Clarify the deliverable**
   - Determine whether the user wants a quick endpoint list, a full feature-parity reference, or a reusable service skill.

2. **Gather primary sources**
   - Search for official developer docs, API references, changelogs, and machine-readable specs (OpenAPI/Swagger JSON or YAML, GraphQL schemas, JSON Schema, `.well-known` discovery files, official SDKs).
   - If the service has no official public API, state that plainly up front and inspect well-known open-source clients or integrations (such as Home Assistant integrations, CLI tools, or published SDKs on GitHub, PyPI, or npm) to document community-known endpoints.
   - Watch for name collisions with unrelated companies or products and exclude them.

3. **Build the endpoint inventory**
   - Group endpoints by domain (for example: Authentication, User/Account, Core Resources, Search/Filtering, Files/Uploads, Notifications/Sync/Streaming, Static/Public Assets).
   - For each endpoint, record:
     - HTTP method
     - Full URL or base host + path (with path parameters clearly marked)
     - Purpose and key query/body parameters
     - Source (official doc or specific client repo)
   - Clearly flag endpoints that are:
     - Official vs. private/undocumented
     - Seen in only one community source (unverified)
     - Deprecated or legacy
     - Local-only vs. remote/cloud

4. **Document cross-cutting mechanics**
   - **Authentication**: auth type (Bearer token, API key header, OAuth 2.0, token refresh), required headers, and how to look up user or workspace IDs dynamically rather than hardcoding them.
   - **Formats and pagination**: content types, pagination headers or cursors, total result headers, sorting, and filter syntax.
   - **Versioning, concurrency, and limits**: API version headers, ETags or conditional-request headers (`If-Match`, `If-Unmodified-Since`), rate-limit headers, backoff behavior, and notable status codes.
   - **Write safety**: separate read, write, and destructive delete operations clearly, and note any dry-run or version-check safeguards.

5. **Optional read-only verification**
   - Only when the user explicitly authorizes read-only checks against their own account (using credentials from environment variables, never printed): test representative `GET` endpoints to catch differences between docs and live behavior (rejected parameters, missing totals, stricter filter rules, status code quirks).
   - Delete any temporary response files that may contain tokens or keys (such as key-introspection responses) before finishing.
   - Label any untested sections (such as local-only or write endpoints) as docs-only.

6. **Deliver the report and ask about creating a service skill**
   - Present the grouped endpoint tables, a concise high-level authentication summary, observed quirks and caveats, and the exact source URLs used.
   - Always ask the user whether they want you to create a dedicated skill for working with that website's API. If they say yes, save a reusable skill (without embedding secrets) covering its endpoint inventory, authentication flow, pagination and rate limits, write/delete guardrails, and observed quirks.
