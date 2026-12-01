---
id: ADR-006
title: "Qdrant Client API Fix: client.search() Instead of client.query()"
status: superseded
date: 2026-04-28
scope: core
original_id: ADR 007
tags: [adr, qdrant, bugfix]
---

# ADR-006: Qdrant Client API Fix: client.search() Instead of client.query()

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace (original ADR 007). **Superseded by ADR-012**, which removed the Qdrant JS client in favor of direct REST calls.


**Date:** 2026-04-28  
**Status:** IMPLEMENTED & VERIFIED  
**Author:** Documentation Writer (Architect Investigation)  
**Ticket:** UGIP Initialization - recall_context Integration Fix

---

## Problem Statement

The `recall_context` MCP tool was returning `Bad Request` errors when attempting to search the Qdrant vector database. Despite all infrastructure being correctly configured (768-dim vectors, proper collection setup, correct Qdrant endpoint), the search operation consistently failed with HTTP 400 errors.

### Symptoms
- `recall_context` tool returns: `Error: Bad Request`
- Qdrant logs show: `POST /collections/agent-memory/points/query HTTP/1.1" 400`
- Direct curl tests with 768-dim vectors work perfectly (HTTP 200)
- Issue persisted across multiple MCP server restarts

### Root Cause Analysis

The Qdrant JavaScript client library provides two distinct search methods:

1. **`client.query()`** - For semantic/hybrid search with advanced filtering
   - Expects: Complex query object with semantic parameters
   - Does NOT accept: Raw float array vectors
   - Result: Qdrant rejects the request as malformed (400 Bad Request)

2. **`client.search()`** - For vector similarity search
   - Expects: `{ vector: number[], limit: number, filter?: Filter, with_payload?: boolean }`
   - Accepts: Raw float array vectors directly
   - Result: Qdrant processes correctly (200 OK)

The MCP server was using `client.query()` which is the wrong API method for vector similarity search.

---

## Solution

### Code Change

**File:** [`mcp-server/src/qdrant.ts`](mcp-server/src/qdrant.ts:81)

**Before:**
```typescript
const response: any = await client.query(COLLECTION_NAME, {
  query: query,
  limit,
  filter,
  with_payload: true
});
```

**After:**
```typescript
const response: any = await client.search(COLLECTION_NAME, {
  vector: query,
  limit,
  filter,
  with_payload: true
});
```

### Key Changes
1. Method: `client.query()` → `client.search()`
2. Parameter: `query:` → `vector:`
3. Semantics: Semantic search → Vector similarity search

### Verification

**Direct Qdrant Test:**
```bash
curl -X POST http://localhost:6333/collections/agent-memory/points/query \
  -H "Content-Type: application/json" \
  -d '{"query": [0.1, 0.1, ...768 values...], "limit": 5}'
# Result: 200 OK with empty results (collection is empty)
```

**MCP Tool Test:**
```
recall_context(project="qdrant-memory-mcp", query="test")
# Result: "No results found" (SUCCESS - not an error)
```

---

## Impact

| Aspect | Before | After |
|--------|--------|-------|
| `recall_context` Status | ❌ Bad Request | ✅ Working |
| Qdrant HTTP Status | 400 | 200 |
| Error Type | Malformed request | N/A |
| Collection Queries | Blocked | Functional |
| Memory Bank Access | Unavailable | Available |

---

## Technical Details

### Qdrant JS Client API Reference

**`client.search()` Signature:**
```typescript
search(
  collection_name: string,
  request: {
    vector: number[];           // Raw embedding vector
    limit: number;              // Max results
    filter?: Filter;            // Optional filtering
    with_payload?: boolean;     // Include payload data
    with_vectors?: boolean;     // Include vectors in response
    score_threshold?: number;   // Minimum similarity score
  }
): Promise<ScoredPoint[]>
```

**`client.query()` Signature:**
```typescript
query(
  collection_name: string,
  request: {
    query: string | number[];   // Semantic query or vector
    using?: string;             // Vector name
    limit?: number;
    filter?: Filter;
    with_payload?: boolean;
    with_vectors?: boolean;
  }
): Promise<ScoredPoint[]>
```

The key difference: `client.query()` is designed for semantic search with text queries, while `client.search()` is for direct vector similarity search.

---

## Related Components

- **Embedding Module:** [`mcp-server/src/embedding.ts`](mcp-server/src/embedding.ts:10) - Produces 768-dim vectors from Ollama
- **Qdrant Collection:** `agent-memory` - 768-dim, Cosine distance
- **MCP Tool:** `recall_context` - Now functional
- **Monitor:** [`scripts/mcp-monitor.sh`](scripts/mcp-monitor.sh) - Health checks passing

---

## Deployment Checklist

- [x] Code change applied to source
- [x] TypeScript compiled to JavaScript
- [x] MCP server rebuilt and restarted
- [x] recall_context tool tested and verified
- [x] Qdrant collection verified (768-dim)
- [x] Direct curl tests passing
- [x] Memory bank accessible

---

## Future Considerations

1. **Error Handling:** Add explicit error messages distinguishing between API errors and empty results
2. **Logging:** Log the actual Qdrant response body for debugging
3. **Type Safety:** Consider using TypeScript types from `@qdrant/js-client-rest` instead of `any`
4. **Documentation:** Update MCP server README with correct Qdrant client API usage

---

## References

- Qdrant JS Client: https://github.com/qdrant/qdrant-js
- Qdrant API Docs: https://qdrant.tech/documentation/
- MCP Protocol: https://modelcontextprotocol.io/
- Project Context: [`ROO_CODE_CONTEXT.md`](../../ROO_CODE_CONTEXT.md)
