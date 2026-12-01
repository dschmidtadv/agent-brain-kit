---
id: ADR-014
title: "MCP Proxy Timeout: Restore Schema Flattener for FastMCP Servers"
status: accepted
date: 2026-05-22
scope: core
original_id: ADR-2026-05-22 (schema flattener)
tags: [adr, mcp-proxy, aws, timeout]
---

# ADR-014: MCP Proxy Timeout: Restore Schema Flattener for FastMCP Servers

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace. A later memory flush (2026-06-26) records it as ACCEPTED. The flattener ships as `scripts/mcp-schema-flattener.py`.


### Root Cause
`@arvoretech/mcp-proxy` v1.14.1 uses AJV v8 (JSON Schema Draft-07). AWS Labs FastMCP servers emit JSON Schema Draft 2020-12 with `$defs` references. AJV hangs when compiling `$defs` schemas, causing the MCP SDK 60-second `REQUEST_TIMEOUT_MS` to fire.

The previous code session incorrectly removed `mcp-schema-flattener.py` from `aws-cloudwatch`, `aws-documentation`, and `aws-iam` upstreams in `MCP_PROXY_UPSTREAMS`.

### Fix Required (2 files)

**File 1: mcp_settings.json — MCP_PROXY_UPSTREAMS**
Restore `python3 mcp-schema-flattener.py` wrapper for:
- aws-cloudwatch
- aws-documentation  
- aws-lambda
- aws-iam

Keep aws-ecs as direct `uvx` (no $defs in its schemas).

**File 2: scripts/mcp-schema-flattener.py line 188**
Change `bufsize=1` → `bufsize=0` to fix Python 3.12 binary mode buffering warning.

### Key Insight
- `timeout: 120000` in mcp_settings.json is Roo Code client-side only — does NOT affect MCP SDK internal 60s timeout
- The 60s timeout is hardcoded in `@modelcontextprotocol/sdk/dist/esm/shared/protocol.js:307`
- aws-ecs works without flattener because it uses simple schemas without $defs

### ADR Location
`.ai-memory/ADR-2026-05-22-mcp-proxy-schema-flattener-restoration.md`
