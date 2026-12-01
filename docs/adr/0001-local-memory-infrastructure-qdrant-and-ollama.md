---
id: ADR-001
title: "Local Memory Infrastructure: Qdrant and Ollama on Docker Compose"
status: accepted
date: 2026-04-23
scope: core
original_id: ADR-001 (Phase 1 Local Infrastructure)
tags: [adr, architecture, qdrant, ollama, docker-compose]
---

# ADR-001: Local Memory Infrastructure: Qdrant and Ollama on Docker Compose

> **Provenance:** The full original (`ADR_001_PHASE_1_LOCAL_INFRASTRUCTURE.md`) was not in the
> Qdrant export. This record is assembled from the "Phase 1 Documentation Summary" stored in the
> `qdrant-memory-mcp` namespace, which lists the decisions and their rationale. Wording below is
> condensed from that summary; nothing was added.

**Date:** 2026-04-23
**Status:** Accepted (implemented as `docker-compose.yml`)

## Context

The legacy AnythingLLM deployment had UTF-8 errors, stripped headers, and coupled the memory
store to one application. Agents needed a headless, containerized vector store and a local
embedding engine.

## Decision

1. **Qdrant as the vector database** (considered: Pinecone, Weaviate, Milvus, LanceDB). HNSW
   indexing, metadata filtering for project isolation, single Docker image, same codebase locally
   and in AWS.
2. **Ollama for local embeddings only** (`nomic-embed-text`, 768 dimensions). No cost, nothing
   leaves the machine, fast feedback. Production uses AWS Bedrock Titan v2 instead.
3. **Docker Compose for orchestration** (considered: Kubernetes, manual Docker). One YAML file,
   identical stacks across developer machines, maps onto ECS task definitions.
4. **Bind mounts for persistence** (considered: named volumes). Data visible on the host for
   inspection, backup and reset.
5. **Resource limits and health checks.** Qdrant 4 GB, Ollama 2 GB.
6. **A custom bridge network** (`qdrant-mcp-network`) for service isolation and DNS discovery.

## Consequences

- Services: Qdrant on `localhost:6333`, Ollama on `localhost:11434`, data in `./qdrant_data` and
  `./ollama_data`.
- About 6 GB of memory reserved for the stack; first Ollama start pulls the model (2 to 5 minutes).
- Local and production embeddings differ in dimension, so vectors are not portable between them
  (see ADR-015: re-embed from Markdown rather than copy vectors).
