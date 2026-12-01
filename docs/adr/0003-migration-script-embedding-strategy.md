---
id: ADR-003
title: "Migration Script Embedding Strategy"
status: accepted
date: 2026-04-27
scope: core
original_id: ADR-006
tags: [adr, embeddings, migration, qdrant]
---

# ADR-003: Migration Script Embedding Strategy

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace (original ADR-006). The `migrate-docs.sh` script it describes is not shipped in the kit; the principle (never store placeholder vectors, always embed real text) is applied by `scripts/brain/seed_adrs.py`.


**Date:** 2026-04-27  
**Status:** PROPOSED (Requires Implementation)  
**Issue:** #22 Phase 2 - Markdown Migration to Qdrant  
**Architect:** Architect Mode Review  

---

## Context

The migration script ([`scripts/migrate-docs.sh`](../scripts/migrate-docs.sh)) indexes markdown files from both repository `.ai-memory/` directories and OneDrive Roo_Memory directories to Qdrant vector DB. The script successfully implements:

- ✅ Dual-source file reading (repository + OneDrive)
- ✅ Archive flag system (prevents re-indexing unchanged files)
- ✅ Qdrant REST API integration
- ✅ 56 files successfully indexed (jira-sync test)

However, the current implementation uses **dummy vectors** for all indexed files, which breaks semantic search functionality.

---

## Problem Statement

### Current Implementation (DEFECTIVE)

**File:** [`scripts/migrate-docs.sh:167-171`](../scripts/migrate-docs.sh:167)

```bash
# Generate embedding using Ollama via MCP server
# For now, create a dummy vector (768 dimensions for nomic-embed-text)
local vector="[$(printf '0.1,%.0s' {1..768} | sed 's/,$//')"
vector="${vector}]"
```

### Why This Breaks Semantic Search

1. **All 56 indexed files have identical vectors:** `[0.1, 0.1, 0.1, ..., 0.1]` (768 dimensions)
2. **Qdrant uses ANN (Approximate Nearest Neighbor) search:** All files are equidistant from any query vector
3. **The `recall_context` tool** ([`mcp-server/src/tools.ts:115`](../mcp-server/src/tools.ts:115)) calls:
   - `getEmbedding(query)` → generates real embedding for the query
   - `searchVectors()` → searches Qdrant for nearest neighbors
4. **Result:** With identical stored vectors, search returns **random results** instead of semantically relevant documents
5. **Impact:** The entire vector memory bank is non-functional for semantic recall

### Example Failure Scenario

```
Query: "Docker setup configuration"
Expected: Returns DOCKER_QUICK_REFERENCE.md (semantically relevant)
Actual: Returns random file (all vectors are identical)
```

---

## Decision

**The migration script MUST generate real embeddings via Ollama before pushing to Qdrant.**

### Implementation Strategy

Replace the dummy vector generation with a call to Ollama's embedding API:

```bash
# Generate real embedding via Ollama
generate_embedding() {
    local text=$1
    local truncated=$(echo "$text" | head -c 4096)  # Limit to 4KB
    
    local response=$(curl -s -X POST http://localhost:11434/api/embeddings \
        -H "Content-Type: application/json" \
        -d "{\"model\": \"nomic-embed-text\", \"prompt\": $(echo "$truncated" | jq -Rs .)}")
    
    echo "$response" | jq '.embedding'
}
```

### Updated `push_to_qdrant()` Function

```bash
push_to_qdrant() {
    local file_path=$1
    local file_name=$(basename "$file_path")
    local repo_name=$2
    
    if [ "$DRY_RUN" = true ]; then
        log_info "[DRY-RUN] Would push to Qdrant: $file_name (repo: $repo_name)"
        return 0
    fi
    
    # Read file content
    local file_content=$(cat "$file_path")
    
    # Generate real embedding via Ollama
    local vector=$(generate_embedding "$file_content")
    if [ -z "$vector" ] || [ "$vector" = "null" ]; then
        log_warning "Failed to generate embedding for: $file_name"
        return 1
    fi
    
    # Create JSON payload for Qdrant
    local json_content=$(echo "$file_content" | jq -Rs .)
    local timestamp=$(date -u +%Y-%m-%dT%H:%M:%SZ)
    local point_id=$(echo "$file_path" | md5sum | tr -d ' -' | head -c 16)
    
    # Create point payload with required fields
    local payload=$(cat <<EOF
{
    "file_name": "$file_name",
    "repository": "$repo_name",
    "content": $json_content,
    "indexed_at": "$timestamp",
    "file_path": "$file_path"
}
EOF
)
    
    # Push to Qdrant REST API with correct format
    local response=$(curl -s -X PUT "$QDRANT_URL/collections/$QDRANT_COLLECTION/points?wait=true" \
        -H "Content-Type: application/json" \
        -d "{\"points\": [{\"id\": $point_id, \"vector\": $vector, \"payload\": $payload}]}" 2>&1)
    
    # Check if push was successful
    if echo "$response" | grep -q '"status":"ok"'; then
        log_info "Pushed to Qdrant: $file_name"
        return 0
    else
        log_warning "Failed to push to Qdrant: $file_name - $response"
        return 1
    fi
}
```

---

## Consequences

### Positive
- ✅ Semantic search becomes functional
- ✅ `recall_context` tool returns relevant documents
- ✅ Vector memory bank works as designed
- ✅ Enables AI agent to retrieve contextually relevant information

### Negative
- ⚠️ Requires Ollama to be running during migration
- ⚠️ Migration time increases (embedding generation adds latency)
- ⚠️ Network dependency on Ollama endpoint

### Mitigation
- Document that Ollama must be running: `docker-compose up ollama-local`
- Add error handling for Ollama connection failures
- Provide fallback to dummy vectors with warning (for testing only)

---

## Related Decisions

- **ADR-005:** Architect Review & Phase 1 Critical Fixes
- **ADR-004:** Hybrid Embeddings (Ollama local, Bedrock production)
- **ADR-003:** Qdrant as Single Source of Truth

---

## Implementation Checklist

- [ ] Update `push_to_qdrant()` to call Ollama embedding API
- [ ] Add `generate_embedding()` helper function
- [ ] Replace `$RANDOM`-based point IDs with deterministic hash
- [ ] Make `APPS_DIR` and `MEMORY_DIR` configurable via environment variables
- [ ] Add error handling for Ollama connection failures
- [ ] Test with jira-sync repository (56 files)
- [ ] Verify semantic search works via `recall_context` tool
- [ ] Update migration script documentation
- [ ] Create PR with fixes and link to ADR-006

---

## Approval

- **Architect:** ✅ Approved (with required implementation)
- **Code Review:** ⏳ Pending
- **Documentation:** ⏳ Pending

---

**Next Steps:** Implement the embedding strategy fix and re-test semantic search functionality before merge.
