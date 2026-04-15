---
# ============================================================
# Confluence Sync Metadata
# ============================================================

# Page identity
confluence_page_id: "{{PAGE_ID}}"
confluence_space_id: "{{SPACE_ID}}"
confluence_space_key: "{{SPACE_KEY}}"
confluence_space_name: "{{SPACE_NAME}}"
confluence_cloud_id: "{{CLOUD_ID}}"
confluence_base_url: "{{BASE_URL}}"
confluence_web_url: "{{WEB_URL}}"

# Content
title: "{{TITLE}}"
type: "{{TYPE}}"
subtype: "{{SUBTYPE}}"
status: "{{STATUS}}"

# Authorship
author_display_name: "{{AUTHOR_DISPLAY_NAME}}"
author_atlassian_id: "{{AUTHOR_ATLASSIAN_ID}}"

# Timestamps
last_modified: "{{LAST_MODIFIED}}"     # YYYY-MM-DD (from Confluence)
first_synced_at: "{{FIRST_SYNCED_AT}}" # YYYY-MM-DD (set on first sync, never updated)
synced_at: "{{SYNCED_AT}}"             # YYYY-MM-DD (updated on every sync)

# Hierarchy
parent_id: null           # Not available via current MCP scopes — update if known
parent_type: null         # ditto
version: null             # Not available via current MCP scopes — update if known

# Children
descendants_count: {{DESCENDANTS_COUNT}}

# Comments
footer_comments_count: {{FOOTER_COMMENTS_COUNT}}
inline_comments_count: {{INLINE_COMMENTS_COUNT}}

# Publish controls (optional — set before running /confluence-sync publish)
# publish_version_message: ""   # short message attached to the version on update
---

# {{TITLE}}

> **Confluence page** · Space: **{{SPACE_NAME}}** (`{{SPACE_KEY}}`) · Status: `{{STATUS}}`
> Author: **{{AUTHOR_DISPLAY_NAME}}** · Last modified: **{{LAST_MODIFIED}}**
> [Open in Confluence]({{WEB_URL}})

---

{{BODY_CONTENT}}

---

## Inline Comments

> All inline comments retrieved via Confluence API as of **{{SYNCED_AT}}**.
> Resolution status shown in brackets. {{FOOTER_NOTE}}

{{INLINE_COMMENTS_SECTION}}

---

## Footer Comments

> All footer (page-level) comments retrieved via Confluence API as of **{{SYNCED_AT}}**.

{{FOOTER_COMMENTS_SECTION}}
