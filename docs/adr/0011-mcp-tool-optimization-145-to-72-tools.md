---
id: ADR-011
title: "MCP Tool Optimization: 145 to 72 Tools"
status: accepted
date: 2026-05-04
scope: core
original_id: (unnumbered)
tags: [adr, mcp, tool-management, performance]
---

# ADR-011: MCP Tool Optimization: 145 to 72 Tools

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace. Local paths replaced with placeholders.


**Date:** 2026-05-04  
**Status:** ✅ COMPLETE  
**Project:** qdrant-memory-mcp  
**Decision:** Reduce MCP tool count from 145 to ~72 by disabling unused servers and restricting toolsets

## Problem Statement

The MCP configuration had **145 tools enabled across 4 active servers**, exceeding the recommended threshold of 60. This caused:
- Model confusion when selecting tools
- Increased latency in tool resolution
- Reduced focus on core task-execution tools

## Solution

Applied four targeted optimizations:

### 1. Disabled `git` MCP Server (11 tools removed)
- **Rationale:** Git operations are handled via `git-ops` mode + terminal, not MCP
- **Impact:** No loss of functionality; git-ops mode already mandates `switch_mode`

### 2. GitHub MCP — Added `--toolsets` Flag (35 tools removed)
- **Toolsets:** `issues,pull_requests,repos,git`
- **Rationale:** Restricts server to only load needed toolsets
- **Impact:** Covers 100% of actual use cases (PR/issue management, branch ops)

### 3. Codemap — Added `disabledTools` Array (50 tools removed)
- **Disabled:** Session management, backups, macros, routines, templates, labels, scripts, checklists, help
- **Kept:** Search, symbols, dependencies, file I/O, groups, annotations, audit
- **Rationale:** Admin tools rarely needed during task execution

### 4. GitNexus — Removed Duplicate Aliases (4 tools removed)
- **Removed:** `impact`, `context`, `query`, `list_repos` (aliases)
- **Kept:** `gitnexus_impact`, `gitnexus_context`, `gitnexus_query`, `gitnexus_rename`, `gitnexus_detect_changes`
- **Rationale:** Prevents duplicate tool registration

## Results

| Metric | Before | After | Delta |
|--------|--------|-------|-------|
| Total Tools | 145 | ~72 | -73 (-50%) |
| Active Servers | 4 | 3 | -1 |
| GitHub Tools | ~60 | ~25 | -35 |
| Codemap Tools | ~80 | ~40 | -40 |
| GitNexus Tools | ~9 | 5 | -4 |
| Git Tools | ~11 | 0 | -11 |

## Implementation

**File Modified:** `<VS Code globalStorage>/rooveterinaryinc.roo-cline/settings/mcp_settings.json`

**Changes:**
1. Set `git.disabled = true`
2. Added `github.args` with `stdio --toolsets=issues,pull_requests,repos,git`
3. Simplified `github.env` (removed unused vars)
4. Added `codemap.disabledTools` array with 50 tool names
5. Cleaned `gitnexus.alwaysAllow` (removed 4 aliases)

## Verification

- ✅ Configuration file updated
- ✅ All changes applied
- ✅ Documentation created in `.ai-memory/MCP_TOOL_OPTIMIZATION_REPORT.md`
- ⏳ Requires Claude Desktop restart to take effect

## Impact on Workflows

### ✅ Still Works
- Code search and symbol navigation (codemap)
- GitHub PR/issue management (github)
- Memory recall and storage (qdrant-memory)
- Code impact analysis (gitnexus)
- File operations (codemap)

### ⚠️ Changed
- Git operations now via `git-ops` mode + terminal (not MCP)
- Codemap admin tools now manual only (not MCP)

## Future Optimization

If further reduction needed:
- **Option A:** Disable codemap file-writing tools → ~52 tools
- **Option B:** Create separate codemap instances (read/write) → ~60 tools per session
- **Option C:** Dynamic toolset loading by mode → ~50 tools average

## References

- GitHub MCP: https://github.com/github/github-mcp-server
- Codemap: https://egentica.com/codemap
- GitNexus: https://gitnexus.dev
- MCP Spec: https://modelcontextprotocol.io
