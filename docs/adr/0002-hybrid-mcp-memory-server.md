---
id: ADR-002
title: "Hybrid MCP Memory Server"
status: accepted
date: 2026-04-24
scope: core
original_id: ADR-002 (Phase 2 MCP Server; a second, unrelated ADR-002 exists)
tags: [adr, architecture, mcp-server, embeddings, typescript]
---

# ADR-002: Hybrid MCP Memory Server

> **Provenance:** The full original (`ADR_002_PHASE_2_MCP_SERVER.md`) was not in the Qdrant export.
> This record is assembled from the "Phase 2 Documentation Summary" stored in the
> `qdrant-memory-mcp` namespace. The original number ADR-002 was later reused for the Dual-Brain
> decision, so the kit renumbers both. The "As built" notes come from the current source in
> `mcp-server/src`. The summary is undated; 2026-04-24 is an estimate between Phase 1 (04-23)
> and the dual-brain ADR (04-28).

**Status:** Accepted

## Context

Agents had no memory tools, and the legacy transport (SSE) was deprecated.

## Decision

1. **Two MCP tools:** `memorize_context` (chunk, embed, store with `project`, `tags`, `timestamp`,
   `source`) and `recall_context` (embed query, filtered vector search, Markdown result).
2. **Hybrid embedding routing:** Ollama when `NODE_ENV=local`, AWS Bedrock Titan v2 in production.
   One codebase for both.
3. **Qdrant with HNSW filtering:** collection `agent-memory`, cosine distance, `m=16`,
   `ef_construct=200`, project isolation through a `project` payload filter.
4. **Chunking with overlap** so context carries across chunk boundaries.
5. **Streamable HTTP transport** for ALB compatibility and stateless scaling on Fargate.
6. **TypeScript on Node.js** for type safety and the official MCP SDK.

## As built (kit source, 2026-11)

- Production uses a separate 1024-dimension collection (`agent-memory-prod`) instead of
  normalizing Bedrock vectors down to 768.
- Chunking is fixed-size: 1000 characters with a 200-character overlap (`chunking.ts`).
- stdio is the transport in use. `transports/http-transport.ts` is still a placeholder that
  returns a fixed response.
- Kit additions (ADR-015): `doc_id`, `doc_type` and `scope` payload fields, and multi-namespace
  recall via `include` and `BRAIN_DEFAULT_INCLUDE`.
