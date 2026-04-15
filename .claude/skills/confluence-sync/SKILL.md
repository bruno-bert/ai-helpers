---
name: confluence-sync
description: >
  Bidirectional Confluence ↔ local Markdown sync.
  Pull: fetch one or more pages from Confluence to local Markdown files under
  docs/confluence/<space-slug>/. Fetches page body (ADF → Markdown),
  inline and footer comments with replies, descendants, and all metadata.
  Publish: push a local Markdown file back to Confluence — either creating a
  new page or updating an existing one — using the frontmatter for identity.
  Use for "sync", "pull", "mirror", "save", "publish", "push", or
  "create page" requests.
argument-hint: "[pull] <page-id> [page-id ...] | publish <file.md> [file.md ...]"
---

# Confluence ↔ Local Markdown Sync (bidirectional)

Sync one or more Confluence pages to human-readable Markdown files that
mirror the Confluence space structure locally.

## Supporting files

- [`scripts/adf_to_md.py`](scripts/adf_to_md.py) — converts the raw ADF
  JSON body from the MCP response into Markdown. **Always use this script
  instead of converting ADF by hand.**
- [`scripts/md_to_publish.py`](scripts/md_to_publish.py) — strips the
  auto-generated sync header and comments appendix from a local page file,
  returning only the publishable body. **Always use this script instead of
  extracting the body by hand.**
- [`templates/page.md`](templates/page.md) — the YAML frontmatter +
  content template that every synced page follows.

---

## Invocation

### Pull (Confluence → local)

```
/confluence-sync [pull] <page-id> [page-id ...] [--dir <output-dir>]
```

- `pull` — optional keyword; default mode when no subcommand is given.
- `<page-id>` — one or more numeric Confluence page IDs (space-separated).
- `--dir` — optional override for the output directory root.
  Defaults to `docs/confluence/<space-name-slug>/`.

Examples:
```
/confluence-sync 4740579340
/confluence-sync pull 4740579340 4758241354 4758241371
/confluence-sync 4740579340 --dir docs/confluence/polyphonic
```

### Publish (local → Confluence)

```
/confluence-sync publish <file.md> [file.md ...]
```

- `publish` (alias: `push`) — publishes one or more local Markdown files to
  Confluence.
- If the file's frontmatter contains `confluence_page_id` → **update** that
  existing page.
- If the file has no `confluence_page_id` → **create** a new page using the
  `confluence_space_key` (or `confluence_space_id`) from frontmatter.

**Minimum frontmatter for a new page:**
```yaml
---
title: "My New Page"
confluence_space_key: "POLYPHONIC"
# optional:
# confluence_cloud_id: "<uuid>"  # resolved automatically if absent
# parent_id: "4740579340"        # sets the parent page
# publish_version_message: "first draft"
---

Page content goes here...
```

Examples:
```
/confluence-sync publish docs/confluence/polyphonic/my-new-page.md
/confluence-sync push docs/confluence/polyphonic/my-page.md docs/confluence/polyphonic/other.md
```

---

## Pull procedure

Follow these steps **for every page ID** in `$ARGUMENTS`.

### Step 1 — Resolve cloud ID

Call `getAccessibleAtlassianResources`. Extract the `id` field of the
Confluence entry (the UUID). Store it as `CLOUD_ID`. If already known
from a previous call in this session, reuse it.

### Step 2 — Fetch page

Call `getConfluencePage(cloudId: CLOUD_ID, pageId: PAGE_ID)`.

The result is a large JSON. Key fields to capture:
- `id` — page ID
- `title` — page title
- `type`, `subtype`, `status`
- `author.displayName`, `author.avatarUrls` (derives `author_atlassian_id`
  from the avatar URL path segment)
- `lastModified` — last modified human date
- `space.id`, `space.key`, `space.name`
- `_links.webui` — relative path
- `body` — full ADF document (will be converted in Step 5)

The MCP response may be written to a file. Read it with `read_file` if so.

### Step 3 — Fetch comments (run in parallel)

Call all three in parallel:

```
getConfluencePageInlineComments(cloudId, pageId)
getConfluencePageFooterComments(cloudId, pageId)
getConfluencePageDescendants(cloudId, pageId)
```

For each **inline comment** returned, fetch its replies in parallel using:
```
getConfluenceCommentChildren(cloudId, commentId, commentType: "inline")
```

For each **footer comment** returned, fetch its replies in parallel using:
```
getConfluenceCommentChildren(cloudId, commentId, commentType: "footer")
```

Collect all results before proceeding.

### Step 4 — Determine output path

1. Slugify the space name: lowercase, replace spaces and special chars with
   `-`, strip leading/trailing `-`.
   Example: `"Polyphonic"` → `polyphonic`

2. Slugify the page title: lowercase, replace spaces and special chars with
   `-`, collapse multiple `-` into one, strip leading/trailing `-`.
   Example: `"[P50] Vision on Polyphonic MVP 1"` → `p50-vision-on-polyphonic-mvp1`

3. Output path: `docs/confluence/<space-slug>/<page-slug>.md`
   (or the `--dir` override + `/<page-slug>.md` if provided)

4. If the file already exists, **overwrite** it — this is a sync, not a
   first-time creation. Preserve the original `first_synced_at` from the
   existing frontmatter if you can read it; otherwise use today's date.

### Step 5 — Convert ADF body to Markdown

Save the raw MCP page-response JSON to `/tmp/confluence_page_<PAGE_ID>.json`,
then run:

```bash
python3 .claude/skills/confluence-sync/scripts/adf_to_md.py \
    /tmp/confluence_page_<PAGE_ID>.json \
    /tmp/confluence_body_<PAGE_ID>.md
```

Read the output file. This is the converted Markdown body.

**Notes on embedded diagrams and media:**
- The script emits `[Media attachment: <id>]` for embedded images/diagrams
  that have no direct URL. Add a parenthetical note:
  `*(Refer to Confluence for the embedded diagram.)*`
- For `inlineCard` / `blockCard` nodes the script emits the full URL as a
  Markdown link — keep those as-is.

### Step 6 — Inline comments into the body

Where a comment's `inlineOriginalSelection` can be matched to text in the
converted Markdown body, insert a blockquote annotation immediately after
that passage:

```markdown
> 💬 *Inline comment #<id> (<resolutionStatus>) on `<selection>`:*
> <body>
> — *Reply #<reply-id>:* <reply-body>
```

If the selection text cannot be found (e.g. the page was edited after the
comment was created), still include the comment in the standalone comments
section (Step 7) but skip the inline insertion.

### Step 7 — Assemble the final file

Use [`templates/page.md`](templates/page.md) as the structural guide.

The file has three sections:

1. **YAML frontmatter** (between `---` markers) — all sync metadata.
2. **Page body** — the converted Markdown from Step 5, with inline
   comment annotations from Step 6 woven in.
3. **Comments appendix** — a `## Inline Comments` and/or
   `## Footer Comments` section at the bottom listing every comment
   (with all replies) in full, regardless of whether they were inlined.

Write the assembled content to the output path from Step 4.

### Step 8 — Report

After all pages are synced, print a brief summary:

```
Synced 1 page(s):
  ✓ docs/confluence/polyphonic/p50-vision-on-polyphonic-mvp1.md
    Page: [P50] Vision on Polyphonic MVP 1 (ID: 4740579340)
    Inline comments: 12 | Footer comments: 0 | Descendants: 0
```

---

## Publish procedure

Follow these steps **for every file path** in `$ARGUMENTS` after `publish`/`push`.

### Step P1 — Parse the local file

1. Read the Markdown file.
2. Extract all YAML frontmatter fields (everything between the `---` delimiters).
3. Determine the **publish mode**:
   - `confluence_page_id` present → **update** mode
   - `confluence_page_id` absent → **create** mode
4. Collect key fields: `title`, `confluence_page_id`, `confluence_space_key`,
   `confluence_space_id`, `confluence_cloud_id`, `parent_id`,
   `publish_version_message` (optional).
5. If `title` is absent, abort with an error — a title is always required.
6. If in **create** mode and neither `confluence_space_key` nor
   `confluence_space_id` is present, abort with an error.

### Step P2 — Resolve Cloud ID

Same as Pull Step 1: call `getAccessibleAtlassianResources` to obtain
`CLOUD_ID`. If `confluence_cloud_id` is already in the frontmatter, reuse it
and skip the MCP call.

### Step P3 — Resolve Space ID (create mode only)

Required only when creating a new page.

- If `confluence_space_id` is present in frontmatter → use it directly.
- Else call `getConfluenceSpaces(cloudId: CLOUD_ID, keys: [confluence_space_key])`.
  Extract the `id` field from the matching space. Store as `SPACE_ID`.

### Step P4 — Extract publishable body

Save the full local file to `/tmp/publish_input_<slug>.md` (already on disk —
just note its path), then run:

```bash
python3 .claude/skills/confluence-sync/scripts/md_to_publish.py \
    <local-file-path> \
    /tmp/publish_body_<slug>.md
```

Read `/tmp/publish_body_<slug>.md`. This is the clean Markdown body to send
to Confluence.

**What the script strips:**
- YAML frontmatter block
- Auto-generated sync header (`# Title`, `> Confluence page · ...` block,
  and the `---` separator that follows it)
- Comments appendix (`## Inline Comments` and `## Footer Comments` sections)

If the result is empty, abort with an error — do not publish an empty page.

### Step P5 — Publish to Confluence

**Update mode** (page already exists):

Call `updateConfluencePage` with:
```
cloudId:       CLOUD_ID
pageId:        confluence_page_id
title:         title (from frontmatter)
body:          <content of /tmp/publish_body_<slug>.md>
contentFormat: "markdown"
status:        "current"
versionMessage: publish_version_message  (omit if not set)
```

> **Note:** Do NOT pass `parentId` on updates unless you intend to reparent
> the page — omitting it preserves the existing parent.

**Create mode** (new page):

Call `createConfluencePage` with:
```
cloudId:       CLOUD_ID
spaceId:       SPACE_ID
title:         title (from frontmatter)
body:          <content of /tmp/publish_body_<slug>.md>
contentFormat: "markdown"
parentId:      parent_id  (omit if not set in frontmatter)
```

### Step P6 — Update local frontmatter

After a successful Confluence response, update the local file's YAML
frontmatter **in place** (re-write only the frontmatter block, preserve the
body):

**After create:**
- Set `confluence_page_id` from the response
- Set `confluence_space_id` from `SPACE_ID` if not already set
- Set `confluence_web_url` from the response `_links.webui` (prefixed with
  `confluence_base_url`)
- Set `last_modified` to today's date
- Set `first_synced_at` to today's date
- Set `synced_at` to today's date
- Set `version` to `1`

**After update:**
- Set `last_modified` to today's date
- Set `synced_at` to today's date
- Increment `version` by 1 (if known; otherwise leave as-is)
- Remove `publish_version_message` line (or leave it commented out)

### Step P7 — Report

After all files are published, print a brief summary:

```
Published 1 page(s):
  ✓ docs/confluence/polyphonic/my-new-page.md  [CREATED]
    Page: My New Page (ID: 999999999)
    URL: https://acme.atlassian.net/wiki/spaces/POLYPHONIC/pages/999999999

  ✓ docs/confluence/polyphonic/existing-page.md  [UPDATED]
    Page: Existing Page (ID: 4740579340)  version → 5
```

---

## Frontmatter fields reference

| Field | Source | Notes |
| --- | --- | --- |
| `confluence_page_id` | `page.id` | String; written back after create |
| `confluence_space_id` | `page.space.id` or Step P3 | Written on pull and after create |
| `confluence_space_key` | `page.space.key` | |
| `confluence_space_name` | `page.space.name` | |
| `confluence_cloud_id` | Step 1 / Step P2 | The Atlassian cloud UUID |
| `confluence_base_url` | `https://<domain>/wiki` | |
| `confluence_web_url` | `base_url + page._links.webui` | Written back after create |
| `title` | `page.title` | Required for publish |
| `type` | `page.type` | Usually `page` |
| `subtype` | `page.subtype` | Often empty |
| `status` | `page.status` | `current`, `archived`, etc. |
| `author_display_name` | `page.author.displayName` | |
| `author_atlassian_id` | Extracted from avatar URL path | e.g. `5e8b61a630f7770b8429275d` |
| `last_modified` | `page.lastModified` / today | Updated after publish |
| `first_synced_at` | Today's date (set once) | Never overwritten after first set |
| `synced_at` | Today's date | Updated on every pull and publish |
| `parent_id` | Not available via pull MCP scopes | Set manually; used by publish |
| `parent_type` | Not available via pull MCP scopes | Set `null` |
| `version` | Not available via pull MCP scopes | Incremented by publish if known |
| `descendants_count` | `len(descendants.results)` | |
| `footer_comments_count` | `len(footer_comments.results)` | |
| `inline_comments_count` | `len(inline_comments.results)` | |
| `publish_version_message` | Set manually before publish | Optional; cleared after update |

---

## Image / attachment handling

Confluence attachment IDs in the ADF body are **UUIDs** (e.g. `3f4ebb9e-cc31-47ce-aec1-e3aaec6e5a70`).
These are **not** the numeric IDs required by the `fetchAtlassian` ARI format.

### Find the numeric attachment ID

Use CQL search to get the numeric ID and the Confluence download URL:

```
searchConfluenceUsingCql(
  cloudId,
  cql: "type = attachment AND container = <PAGE_ID>"
)
```

The response gives you `"id": "att<numericId>"` and a `_links.webui` preview path of the form
`/pageId/numericId/filename.png`.

### Download the image

The download URL pattern is:
```
https://<domain>/wiki/download/attachments/<pageId>/<filename>
```

Attempt a python3 download:
```python
import urllib.request, base64, os, subprocess

env = subprocess.run(['env'], capture_output=True, text=True).stdout
token, user = '', ''
for line in env.splitlines():
    k = line.upper()
    if 'ATLASSIAN' in k and 'TOKEN' in k and '=' in line:
        token = line.split('=',1)[1].strip()
    if 'ATLASSIAN' in k and ('USER' in k or 'EMAIL' in k) and '=' in line:
        user = line.split('=',1)[1].strip()

req = urllib.request.Request(download_url)
if user and token:
    req.add_header('Authorization', f'Basic {base64.b64encode(f"{user}:{token}".encode()).decode()}')
req.add_header('User-Agent', 'confluence-sync/1.0')

with urllib.request.urlopen(req, timeout=20) as resp:
    data = resp.read()
if b'<html' in data[:200].lower():
    raise ValueError("HTML redirect — auth required or URL wrong")
open(dest_path, 'wb').write(data)
```

If the download fails (no env credentials or HTML redirect), create a stub file
`<image-name>.png.url` in the assets directory with:
```
# Attachment download requires an authenticated Confluence session
# Page: <page URL>
# Attachment numeric ID: <numericId>
# Direct URL: <download URL>
```

### Image location convention

Images always go to `docs/confluence/<space-slug>/assets/<filename>.png`.
Reference them in the Markdown body as relative paths: `./assets/<filename>.png`.

Where `[Media attachment: <uuid>]` appears in the converted body for a known image,
replace it with:
```markdown
![<descriptive alt>](./assets/<filename>.png)
*(Architecture diagram — also available in [Confluence](<page URL>))*
```

---

## Edge cases

- **Large page response**: The MCP may write the result to a file instead
  of returning it inline. Always check for a file path in the response and
  use `read_file` to access it.
- **Nested replies deeper than 1 level**: `getConfluenceCommentChildren`
  returns immediate children only. For deeply threaded discussions, call
  it recursively until no more children are returned.
- **No body content**: If `page.body` is missing or empty, write a note:
  `*(Page body not available — may be a blank page or attachment-only page.)*`
- **Multiple pages in one call**: Process them sequentially (not in
  parallel) to avoid hitting Atlassian API rate limits.
- **Re-sync (file already exists)**: Overwrite completely. Git history
  preserves the previous version. Preserve the original `first_synced_at`
  frontmatter field if present.
