---
id: ADR-005
title: "GitNexus MCP Server Registration"
status: accepted
date: 2026-04-28
scope: core
original_id: ADR-003 (GitNexus registration; a second, unrelated ADR-003 exists)
tags: [adr, gitnexus, mcp-server, configuration]
---

# ADR-005: GitNexus MCP Server Registration

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace. The original reused the number ADR-003, which also names the cross-project memory ADR, so the kit renumbers it. Local paths replaced with placeholders.


**Date:** 2026-04-28
**Status:** ACTIVE
**Decision:** Register GitNexus as a native MCP server in Roo Code so all modes can call `gitnexus_impact()`, `gitnexus_context()`, `gitnexus_query()`, `gitnexus_rename()`, and `gitnexus_detect_changes()` as first-class MCP tools instead of falling back to the CLI.

---

## Problem Statement

During the 3SV Knowledge Check for the `qdrant.ts` refactor task (2026-04-28), the Architect mode fell back to `npx gitnexus impact <target>` CLI calls because the GitNexus MCP server was not registered in `mcp_settings.json`. The AGENTS.md rules reference GitNexus MCP tools by name, but those tools were not available as MCP tool calls.

---

## Solution

Added `gitnexus` entry to:
```
<VS Code globalStorage>/rooveterinaryinc.roo-cline/settings/mcp_settings.json
```

### Entry Configuration
```json
"gitnexus": {
  "command": "npx",
  "args": ["-y", "gitnexus@latest", "mcp"],
  "cwd": "<KIT_ROOT>",
  "disabled": false,
  "alwaysAllow": [
    "gitnexus_impact",
    "gitnexus_context",
    "gitnexus_query",
    "gitnexus_rename",
    "gitnexus_detect_changes"
  ]
}
```

### Key Decisions
- `cwd` set to project root (`qdrant-memory-mcp`), NOT the `mcp-server` subdirectory — GitNexus serves all indexed repos from the repo root
- `gitnexus@latest` used (not a pinned version) to always get current index-compatible tooling
- All 5 primary GitNexus tools added to `alwaysAllow` to prevent approval prompts during impact analysis

---

## Enabled MCP Servers (Post-Change)
| Server | Purpose |
|---|---|
| `gitnexus` | Structural memory — AST, call graphs, blast radius |
| `git` | Git operations via `uvx mcp-server-git` |
| `qdrant-memory` | Semantic memory — ADRs, architectural decisions |

---

## Usage Protocol (Dual-Brain)
All modes MUST now use MCP tools (not CLI) for GitNexus operations:
- **Before any code edit:** `mcp__gitnexus__impact({target, direction: "upstream"})`
- **For symbol context:** `mcp__gitnexus__context({name})`
- **For concept search:** `mcp__gitnexus__query({query})`
- **For safe rename:** `mcp__gitnexus__rename({symbol_name, new_name})`
- **Before commit:** `mcp__gitnexus__detect_changes()`

---

**Requires:** Roo Code restart to activate the new MCP server
**Verified:** JSON validated via python3 json.load() — no syntax errors
**Index:** qdrant-memory-mcp repo indexed at commit af9f085 (2026-04-28)
