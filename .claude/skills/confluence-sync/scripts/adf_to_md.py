#!/usr/bin/env python3
"""
adf_to_md.py — Atlassian Document Format → Markdown converter

Usage:
    python3 adf_to_md.py <input.json> <output.md>

The input JSON must be the raw MCP getConfluencePage response (the file
written by the tool when the result is large), or any JSON that has the
structure:  { "content": { "nodes": [ { ... "body": { ... } } ] } }

It also accepts a plain ADF document object directly:
    { "type": "doc", "content": [ ... ] }
"""

import json
import re
import sys
from pathlib import Path


# ---------------------------------------------------------------------------
# ADF node → Markdown
# ---------------------------------------------------------------------------

def adf_to_md(node: dict, depth: int = 0) -> str:
    t = node.get("type", "")
    children = node.get("content", [])
    marks = node.get("marks", [])
    attrs = node.get("attrs", {})

    # ── Leaf: text ──────────────────────────────────────────────────────────
    if t == "text":
        text = node.get("text", "")
        mark_types = {m["type"] for m in marks}

        if "link" in mark_types:
            href = next(
                (m.get("attrs", {}).get("href", "") for m in marks if m["type"] == "link"),
                "",
            )
            text = f"[{text}]({href})"
        if "code" in mark_types:
            text = f"`{text}`"
        if "strong" in mark_types:
            text = f"**{text}**"
        if "em" in mark_types:
            text = f"*{text}*"
        if "strike" in mark_types:
            text = f"~~{text}~~"
        if "underline" in mark_types:
            text = f"<u>{text}</u>"
        if "subsup" in mark_types:
            mode = next(
                (m.get("attrs", {}).get("type", "") for m in marks if m["type"] == "subsup"),
                "",
            )
            text = f"<sub>{text}</sub>" if mode == "sub" else f"<sup>{text}</sup>"
        if "textColor" in mark_types:
            color = next(
                (m.get("attrs", {}).get("color", "") for m in marks if m["type"] == "textColor"),
                "",
            )
            if color:
                text = f'<span style="color:{color}">{text}</span>'
        return text

    # ── Inline leaves ────────────────────────────────────────────────────────
    if t == "mention":
        return attrs.get("text", "")

    if t == "hardBreak":
        return "\n"

    if t == "rule":
        return "\n\n---\n\n"

    if t == "emoji":
        return attrs.get("text", attrs.get("shortName", ""))

    if t in ("inlineCard", "blockCard", "embedCard"):
        url = attrs.get("url", "")
        return f"[{url}]({url})" if url else ""

    if t == "date":
        ts = attrs.get("timestamp", "")
        # Confluence timestamps are ms since epoch; convert if numeric
        if ts and ts.isdigit():
            from datetime import datetime, timezone
            dt = datetime.fromtimestamp(int(ts) / 1000, tz=timezone.utc)
            return dt.strftime("%Y-%m-%d")
        return ts

    if t == "status":
        return f'[{attrs.get("text", "STATUS")}]'

    if t in ("placeholder", "inlineExtension"):
        return ""

    # ── Media ─────────────────────────────────────────────────────────────────
    if t in ("mediaSingle", "mediaGroup"):
        inner = "".join(adf_to_md(c, depth) for c in children)
        return f"\n{inner}\n" if inner else ""

    if t == "mediaInline":
        inner = "".join(adf_to_md(c, depth) for c in children)
        return inner

    if t == "media":
        alt = attrs.get("alt", "")
        url = attrs.get("url", "")
        media_id = attrs.get("id", "")
        if url:
            return f'![{alt or "image"}]({url})'
        # No direct URL — embedded file attachment
        label = alt or media_id or "attachment"
        return f"[Media attachment: {label}]"

    # ── Block: paragraph ─────────────────────────────────────────────────────
    if t == "paragraph":
        inner = "".join(adf_to_md(c, depth) for c in children)
        return inner + "\n"

    # ── Block: headings ──────────────────────────────────────────────────────
    if t == "heading":
        level = min(max(attrs.get("level", 1), 1), 6)
        inner = "".join(adf_to_md(c, depth) for c in children)
        return f"\n{'#' * level} {inner.strip()}\n"

    # ── Lists ─────────────────────────────────────────────────────────────────
    if t == "bulletList":
        return "\n".join(_list_item(c, depth, "- ") for c in children) + "\n"

    if t == "orderedList":
        order_start = attrs.get("order", 1)
        return (
            "\n".join(
                _list_item(c, depth, f"{order_start + i}. ")
                for i, c in enumerate(children)
            )
            + "\n"
        )

    if t == "taskList":
        lines = []
        for item in children:
            state = item.get("attrs", {}).get("state", "TODO")
            check = "[x]" if state == "DONE" else "[ ]"
            inner = "".join(adf_to_md(c, depth + 1) for c in item.get("content", []))
            lines.append(f"{'  ' * depth}- {check} {inner.strip()}")
        return "\n".join(lines) + "\n"

    if t == "listItem":
        # rendered by parent list, but handle standalone as fallback
        inner = "".join(adf_to_md(c, depth) for c in children)
        return f"{'  ' * depth}- {inner.strip()}\n"

    # ── Code ──────────────────────────────────────────────────────────────────
    if t == "codeBlock":
        lang = attrs.get("language", "")
        inner = "".join(adf_to_md(c, depth) for c in children)
        return f"\n```{lang}\n{inner}\n```\n"

    if t == "blockquote":
        inner = "".join(adf_to_md(c, depth) for c in children)
        return (
            "\n".join(f"> {line}" for line in inner.rstrip("\n").split("\n"))
            + "\n"
        )

    # ── Table ─────────────────────────────────────────────────────────────────
    if t == "table":
        return _render_table(node, depth)

    if t in ("tableRow", "tableHeader", "tableCell"):
        # rendered by _render_table; fallback if encountered standalone
        return "".join(adf_to_md(c, depth) for c in children)

    # ── Panel ─────────────────────────────────────────────────────────────────
    if t == "panel":
        panel_type = attrs.get("panelType", "info").upper()
        inner = "".join(adf_to_md(c, depth) for c in children)
        lines = inner.rstrip("\n").split("\n")
        quoted = "\n".join(f"> {line}" for line in lines)
        return f"\n> **[{panel_type}]**\n>\n{quoted}\n\n"

    # ── Expand / Details ──────────────────────────────────────────────────────
    if t == "expand":
        title = attrs.get("title", "Details")
        inner = "".join(adf_to_md(c, depth) for c in children)
        return f"\n<details><summary>{title}</summary>\n\n{inner.strip()}\n\n</details>\n"

    if t == "nestedExpand":
        title = attrs.get("title", "Details")
        inner = "".join(adf_to_md(c, depth) for c in children)
        return f"\n<details><summary>{title}</summary>\n\n{inner.strip()}\n\n</details>\n"

    # ── Layout ────────────────────────────────────────────────────────────────
    if t in ("layoutSection", "layoutColumn", "doc"):
        return "\n".join(adf_to_md(c, depth) for c in children)

    # ── Decisions ─────────────────────────────────────────────────────────────
    if t == "decisionList":
        return (
            "\n".join(
                "- **[DECISION]** "
                + "".join(adf_to_md(c, depth) for c in item.get("content", [])).strip()
                for item in children
            )
            + "\n"
        )

    if t == "decisionItem":
        inner = "".join(adf_to_md(c, depth) for c in children)
        return f"- **[DECISION]** {inner.strip()}\n"

    # ── Extensions (macros) ───────────────────────────────────────────────────
    if t in ("extension", "bodiedExtension", "inlineExtension"):
        ext_key = attrs.get("extensionKey", t)
        ext_type = attrs.get("extensionType", "")
        inner = "".join(adf_to_md(c, depth) for c in children)
        if inner.strip():
            return f"\n<!-- extension: {ext_type}/{ext_key} -->\n{inner}\n"
        return f"\n<!-- extension: {ext_type}/{ext_key} -->\n"

    # ── Table of contents (toc macro) ─────────────────────────────────────────
    if t == "tableOfContents":
        return "\n*(Table of contents — auto-generated in Confluence)*\n"

    # ── Divider ───────────────────────────────────────────────────────────────
    if t == "horizontalRule":
        return "\n---\n"

    # ── Fallback: render children ─────────────────────────────────────────────
    return "".join(adf_to_md(c, depth) for c in children)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _list_item(item: dict, depth: int, bullet: str) -> str:
    inner = "".join(adf_to_md(c, depth + 1) for c in item.get("content", []))
    indent = "  " * depth
    lines = inner.strip().split("\n")
    result = f"{indent}{bullet}{lines[0]}"
    for line in lines[1:]:
        result += f"\n{indent}  {line}"
    return result


def _render_table(node: dict, depth: int) -> str:
    rows = node.get("content", [])
    headers: list[str] = []
    col_data: list[list[str]] = []

    for row in rows:
        cells = row.get("content", [])
        is_header = any(c["type"] == "tableHeader" for c in cells)
        row_cells = []
        for cell in cells:
            # Flatten cell content, pipe-escape internal pipes
            parts = [adf_to_md(cn, depth).strip() for cn in cell.get("content", [])]
            cell_text = " ".join(filter(None, parts)).replace("|", "\\|")
            # Collapse newlines inside a cell
            cell_text = re.sub(r"\s*\n\s*", " ", cell_text).strip()
            row_cells.append(cell_text)
        if is_header:
            headers = row_cells
        else:
            col_data.append(row_cells)

    if not headers and col_data:
        headers = col_data.pop(0)
    if not headers:
        return ""

    ncols = len(headers)
    md = "\n| " + " | ".join(headers) + " |\n"
    md += "| " + " | ".join(["---"] * ncols) + " |\n"
    for row in col_data:
        while len(row) < ncols:
            row.append("")
        md += "| " + " | ".join(row[:ncols]) + " |\n"
    return md + "\n"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def load_adf(path: Path) -> dict:
    """Load an ADF document from a JSON file.

    Accepts:
    - Raw MCP getConfluencePage response:  {"content": {"nodes": [{ "body": {...} }]}}
    - Plain ADF document object:           {"type": "doc", "content": [...]}
    - MCP search response with body:       {"content": {"nodes": [{ "body": {...} }]}}
    """
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    # MCP getConfluencePage / searchConfluence wrapper
    if "content" in data and "nodes" in data.get("content", {}):
        nodes = data["content"]["nodes"]
        if nodes and "body" in nodes[0]:
            return nodes[0]["body"]

    # Direct ADF document
    if data.get("type") == "doc":
        return data

    # Single page object with body
    if "body" in data:
        return data["body"]

    raise ValueError(
        f"Cannot find ADF body in {path}. "
        "Expected one of: MCP page response, plain ADF doc, or page object with 'body'."
    )


def convert(input_path: Path, output_path: Path) -> int:
    """Convert and write. Returns character count."""
    adf = load_adf(input_path)
    md = adf_to_md(adf)

    # Light post-processing: collapse 3+ consecutive blank lines to 2
    md = re.sub(r"\n{3,}", "\n\n", md)

    output_path.write_text(md, encoding="utf-8")
    return len(md)


def main() -> None:
    if len(sys.argv) < 3:
        print(f"Usage: {sys.argv[0]} <input.json> <output.md>", file=sys.stderr)
        sys.exit(1)

    input_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])

    if not input_path.exists():
        print(f"Error: input file not found: {input_path}", file=sys.stderr)
        sys.exit(1)

    try:
        chars = convert(input_path, output_path)
        print(f"Converted {input_path.name} → {output_path} ({chars:,} chars)")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
