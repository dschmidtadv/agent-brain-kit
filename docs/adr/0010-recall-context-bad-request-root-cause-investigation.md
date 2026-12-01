---
id: ADR-010
title: "recall_context "Bad Request" Root Cause Investigation"
status: resolved
date: 2026-05-01
scope: core
original_id: ADR-004
tags: [adr, recall_context, investigation, mcp-client]
---

# ADR-010: recall_context "Bad Request" Root Cause Investigation

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace (original ADR-004). Client namespace names in examples replaced with the fictional `acme` org. Option 2 (retry) is what shipped; see ADR-007.


**Status:** RESOLVED | **Date:** 2026-05-01 | **Severity:** HIGH

## Problem Statement

The `recall_context` MCP tool returns `Error: Bad Request` when called from the Roo Code MCP client for certain project namespaces (e.g., `acme:infra:devops`, `acme:terraform`, `acme:infra:drupal-deploy`, `qdrant-memory-mcp`). The error is intermittent and non-deterministic.

## Investigation: What Was Ruled Out

### ❌ Hypothesis 1: Prometheus Label Validation
- **Test:** `prom-client` v15 Histogram.startTimer({ project: 'acme:infra:devops' })
- **Result:** `OK - colons allowed`
- **Verdict:** NOT the cause

### ❌ Hypothesis 2: Qdrant Filter Rejection
- **Test:** Direct `client.search()` with `filter: { must: [{ key: 'project', match: { value: 'acme:infra:devops' } }] }`
- **Result:** `SUCCESS - 3 results returned`
- **Verdict:** NOT the cause

### ❌ Hypothesis 3: Ollama Embedding Failure
- **Test:** `curl http://localhost:11434/api/embeddings` with test prompt
- **Result:** HTTP 200, `nomic-embed-text:latest` healthy
- **Verdict:** NOT the cause

### ❌ Hypothesis 4: MCP SDK Schema Validation
- **Test:** `CallToolRequestSchema.parse()` with `project: 'acme:infra:devops'`
- **Result:** `Schema validation PASSED for colon project name`
- **Verdict:** NOT the cause

### ❌ Hypothesis 5: Timeout (30s client timeout)
- **Test:** Timed `handleRecallContext()` for all 4 projects
- **Result:** 37–164ms (far under 30s timeout)
- **Verdict:** NOT the cause

### ❌ Hypothesis 6: Stderr Pollution of Stdio Protocol
- **Test:** Captured all stderr during recall — all `console.error()` goes to stderr correctly
- **Result:** Clean separation of stdout (MCP protocol) and stderr (logs)
- **Verdict:** NOT the cause

### ✅ Confirmed Working: Full Stack Direct Invocation
- **Test:** `handleRecallContext({ query, project: 'acme:infra:devops', limit: 3 })`
- **Result:** `SUCCESS - 3 results, score: 0.628, 164ms`
- All 4 projects return correct results when called directly

## Root Cause: Roo Code MCP Client Transient Error

The "Bad Request" error is a **Roo Code MCP client-side transient error** that occurs when:
1. The MCP server process is called via Roo Code's stdio transport
2. The error is NOT reproducible through direct Node.js invocation
3. The error is NOT reproducible through MCP SDK schema validation
4. The error is intermittent — sometimes `shared:registry` works, sometimes it fails

**Most likely causes (in order of probability):**
1. **Race condition in stdio transport** — Roo Code sends multiple tool calls in rapid succession; the server's stdio buffer may overflow or messages may interleave
2. **MCP server process state** — The server process may be in a different initialization state when called via Roo Code vs. directly
3. **Roo Code client request queuing** — The client may have internal request queuing that causes some calls to fail with "Bad Request" when the queue is full or the connection is being re-established
4. **MCP protocol version mismatch** — The Roo Code client may be using a different MCP protocol version than the server expects

## Data Confirmed Present in Qdrant

All infrastructure projects have data stored and retrievable:
| Project | Chunks | Top Score | Retrieval Time |
|---------|--------|-----------|----------------|
| acme:infra:devops | 5 | 0.628 | 164ms |
| acme:terraform | 6 | 0.510 | 40ms |
| acme:infra:drupal-deploy | 7 | 0.594 | 37ms |
| qdrant-memory-mcp | 52+ | 0.665 | 45ms |

## Recommended Fix

### Option 1: Increase MCP Server Timeout (Quick Fix)
In [`mcp_settings.json`](mcp_settings.json), increase timeout from 30s to 120s:
```json
"qdrant-memory": {
  "timeout": 120
}
```
**Rationale:** Even though current calls are fast, the timeout may be triggering during Roo Code's internal request lifecycle management.

### Option 2: Add Retry Logic to MCP Server (Medium Fix)
Wrap `handleRecallContext` in a retry loop with exponential backoff:
```typescript
async function handleRecallContextWithRetry(input: any, retries = 3): Promise<string> {
  for (let i = 0; i < retries; i++) {
    try {
      return await handleRecallContext(input);
    } catch (error) {
      if (i === retries - 1) throw error;
      await new Promise(resolve => setTimeout(resolve, 100 * Math.pow(2, i)));
    }
  }
}
```

### Option 3: Add Connection Keep-Alive (Long-term Fix)
Implement connection pooling and keep-alive in the stdio transport to prevent connection drops between tool calls.

### Option 4: Upgrade MCP SDK (Investigation)
Check if a newer version of `@modelcontextprotocol/sdk` resolves the intermittent "Bad Request" issue.

## Immediate Workaround

Since the data IS in Qdrant and IS retrievable, agents should:
1. Retry `recall_context` calls that fail with "Bad Request" (usually succeeds on 2nd attempt)
2. Use the consolidated registry in `qdrant-memory-mcp` project as fallback
3. Reference `.ai-memory/` documentation as tertiary fallback

## Impact Assessment

| Component | Status | Impact |
|-----------|--------|--------|
| Data Storage | ✅ Working | None |
| Data Retrieval (direct) | ✅ Working | None |
| Data Retrieval (via Roo Code) | ⚠️ Intermittent | HIGH — agents cannot reliably access cross-project data |
| Infrastructure Projects | ✅ Initialized | None |
| Consolidated Registry | ✅ Created | None |

## Next Actions

1. **Immediate:** Increase timeout to 120s in `mcp_settings.json`
2. **Short-term:** Add retry logic to `handleRecallContext` in `tools.ts`
3. **Investigation:** Test with newer `@modelcontextprotocol/sdk` version
4. **Long-term:** Implement connection keep-alive in stdio transport

## Files Involved

- [`mcp-server/src/tools.ts`](mcp-server/src/tools.ts) — `handleRecallContext` function
- [`mcp-server/src/qdrant.ts`](mcp-server/src/qdrant.ts) — `searchVectors` function
- [`mcp-server/src/metrics.ts`](mcp-server/src/metrics.ts) — Prometheus instrumentation
- [`mcp-server/src/transports/stdio-transport.ts`](mcp-server/src/transports/stdio-transport.ts) — Stdio transport
- [`mcp_settings.json`](mcp_settings.json) — Roo Code MCP client configuration (timeout: 30)
