# Publishing Reference

Read only when the user asks to export or publish. Composing never requires
any of this.

## Contents

1. Privacy gate checklist
2. PDF export
3. Static host setup notes
4. Index templates
5. Commit and push
6. Verifying the live URL
7. Runtime publishing tools
8. Unpublishing

## 1. Privacy gate checklist

Before any publish that leaves the machine, scan the final file (not the
source notes) for:

- names, emails, phone numbers, addresses, or IDs of identifiable people
  (study participants, colleagues, clients)
- health, financial, legal, or other sensitive personal information
- unpublished results, confidential or embargoed material, NDA content
- internal hostnames, private repo URLs, ticket links, dashboards
- credentials, API keys, tokens, proxy login links
- anything the user or the source marked private, draft, or internal

Then show the user, in one message:

```
Destination: <exact URL it will have>
Readable by: <anyone with the link | anyone (public repo) | signed-in viewers>
Indexing: noindex (private) | indexable (public)
Private data found: <list, or "none found">
Publish? (yes / no)
```

Proceed only on an explicit yes for this report in this conversation. If
private data was found, offer to redact it first and re-run the check.

## 2. PDF export

- Preferred: run the `make-pdf` skill on the Markdown version.
- From HTML: any headless browser print works. Example with Chrome or
  Chromium:

  ```bash
  chrome --headless --disable-gpu --no-pdf-header-footer \
    --print-to-pdf=<reports_dir>/<slug>.pdf <reports_dir>/<slug>.html
  ```

  The binary name varies (`google-chrome`, `chromium`, or the app bundle path
  on macOS). Both templates include print CSS, so the deck prints one slide
  per page.
- PDFs stay local. Sharing one is the user's call.

## 3. Static host setup notes

The skill assumes the user already has a site repo cloned locally
(`site_repo`) that deploys on push. If not, offer to help set one up and stop
until they decide. Do not create remote repos or change host settings
unasked.

**GitHub Pages:** serves from a branch (often `main` root or `/docs`) or from
an Actions workflow. Public repos expose every file's source, so noindex does
not hide content. Private-repo Pages access control depends on the account
plan; check before assuming privacy. `/reports/<slug>.html` is the safe URL
form.

**Vercel or Netlify:** a connected git repo deploys on push to the production
branch. Extensionless URLs (`/reports/<slug>`) work only if the project
enables clean URLs; otherwise use `.html`. Password protection, if wanted, is
a host setting the user controls.

**Any host:** to keep crawlers out of the whole reports folder, a
`robots.txt` with `Disallow: /<site_reports_path>` complements the per-page
noindex tag. Add it only with the user's agreement.

## 4. Index templates

### Site landing page (`site_index`)

Insert newest first. Prefer explicit markers if the page has them:

```html
<!-- reports:start -->
...cards...
<!-- reports:end -->
```

Otherwise insert at the top of the existing container of report cards,
matching the existing card markup exactly. If no index exists, offer to create
one with this card format inside a simple page that reuses the document
template's styles.

```html
<a class="report-card" href="{site_reports_path}{slug}.html">
  <div class="report-title">{Title}</div>
  <div class="report-desc">{One-line description}</div>
  <div class="report-meta">
    <span class="badge">{Tag 1}</span>
    <span class="badge">{Tag 2}</span>
    <time datetime="{YYYY-MM-DD}">{Month D, YYYY}</time>
  </div>
</a>
```

Ask for a title, one-line description, and 1 to 3 tags if the user has not
given them; suggest values drawn from the report. Escape `&` as `&amp;`, and
`<`, `>` likewise.

### Local index (`local_index`)

Create it with this header if missing. Insert new rows directly under the
separator, so the newest is first.

```markdown
# Reports

| Title | Tags | Date | Visibility | Link |
|---|---|---|---|---|
| {Title} | {tags} | {YYYY-MM-DD} | private | [View]({full URL or relative path}) |
```

Unpublished local reports may be listed too, with a relative path link.

## 5. Commit and push

Network note: in a sandbox without network access (common in Codex), `git
pull`, `git push`, and the checks in section 6 fail or are blocked until the
user grants network permission. When that happens, stop and tell the user
which command needs approval. Do not retry silently or report success.

```bash
git -C <site_repo> status --short          # stop and ask if unrelated changes are staged
git -C <site_repo> pull --ff-only          # avoid pushing onto a stale branch
git -C <site_repo> add <site_reports_path><slug>.html <site_index>
git -C <site_repo> commit -m "publish: <Title>"
git -C <site_repo> push origin <branch>
git -C <site_repo> rev-parse --short HEAD  # record for the hand-off
```

- `<branch>` is the branch the host deploys from. Read it from the repo
  (`git -C <site_repo> branch --show-current`) and confirm if unsure.
- Never force-push. If the push is rejected, pull, resolve, and retry, or ask.
- Follow the user's commit conventions and attribution rules if their project
  instructions define any.

## 6. Verifying the live URL

Poll until the deploy lands, up to about 5 minutes:

```bash
url="<site_base_url>/<site_reports_path><slug>.html"
for i in $(seq 1 30); do
  code=$(curl -sL -o /dev/null -w '%{http_code}' "$url")
  [ "$code" = "200" ] && break
  sleep 10
done
echo "HTTP $code"
curl -sL "$url" | grep -c "<title>"                      # page served
curl -sL "$url" | grep -ci 'name="robots" content="noindex' # private: expect 1
curl -sL "<site_base_url>/" | grep -c "<slug>"           # index links it
```

If `curl` fails because the sandbox has no network, ask the user for network
permission rather than reporting the deploy as failed or live. If the agent's
shell cannot sleep in the foreground, use whatever wait or
monitor mechanism the runtime provides, or a fetch tool, with the same checks.

Pass: 200, the title present, noindex present for private reports, and the
index linking it. Anything else: report "deploy unconfirmed" with the commit
hash and the failed check. Some hosts cache aggressively; a stale index may
need a minute more, so re-check once before calling it failed.

## 7. Runtime publishing tools

Some agent runtimes can publish a page directly (a hosted artifact or page
tool). When `publish_target` is `runtime`, or the user asks for it:

- Follow that tool's own rules on format, size, and external resources.
- Still run the privacy gate and get an explicit yes.
- Still report the returned URL, and open or fetch it once to confirm it
  renders, if the tool allows.
- Record the URL in `local_index`.

## 8. Unpublishing

If the user wants a report taken down: remove the file and its index card,
commit `unpublish: <Title>`, push, and verify the URL now returns 404. Tell the
user that git history, caches, and anyone who saved a copy still have it; a
full purge needs a history rewrite, which is their decision.
