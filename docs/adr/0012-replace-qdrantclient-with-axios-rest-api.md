---
id: ADR-012
title: "Replace QdrantClient with Axios REST API"
status: accepted
date: 2026-05-19
scope: core
original_id: ADR-2026-05-19
tags: [adr, qdrant, axios]
---

# ADR-012: Replace QdrantClient with Axios REST API

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace. Supersedes ADR-006.


**Date:** 2026-05-19
**Status:** Accepted
**Author:** Architect Review

## Context

The `@qdrant/js-client-rest` library uses `undici` internally for HTTP. A Node.js/undici version incompatibility caused `InvalidArgumentError: invalid onError method` at MCP server startup, preventing the server from initializing.

Error trace:
```
Failed to initialize Qdrant: [TypeError: fetch failed]
[cause]: InvalidArgumentError: invalid onError method
  at Agent.dispatch (.../undici/lib/dispatcher/dispatcher-base.js:188:15)
```

## Decision

Replace all `QdrantClient` usage in `mcp-server/src/qdrant.ts` with direct axios REST API calls. The `searchVectors` function already used this pattern — the fix extends it consistently to `initializeQdrant` and `upsertVectors`.

## Implementation

```typescript
// Before (broken):
import { QdrantClient } from '@qdrant/js-client-rest';
const client = new QdrantClient({ url: QDRANT_URL });
await client.getCollections();

// After (working):
import axios from 'axios';
const axiosClient = axios.create({
  baseURL: QDRANT_URL,
  timeout: 30000,
  validateStatus: () => true
});
const response = await axiosClient.get('/collections');
```

## Consequences

- ✅ MCP server starts successfully
- ✅ Consistent with existing searchVectors pattern
- ✅ No typed client API (manual status checking required)
- ⚠️ `@qdrant/js-client-rest` is now dead code — should be removed from package.json

## Follow-up Required

1. Run: `cd mcp-server && npm uninstall @qdrant/js-client-rest`
2. Update ROO_CODE_CONTEXT.md Core Dependencies section
3. Update Known Issues & Workarounds.md (mark undici issue as resolved)

## Related Changes

- `mcp-server/src/embedding.ts`: Lazy Bedrock client initialization (prevents AWS SDK HTTP agent errors in local mode)
- `mcp-server/src/tools.ts:269`: TypeScript double-cast fix `(error as unknown) as Record<string, unknown>`
