---
id: ADR-004
title: "Dual-Brain Memory Architecture"
status: accepted
date: 2026-04-28
scope: core
original_id: ADR-002
tags: [adr, architecture, dual-brain, gitnexus, qdrant]
---

# ADR-004: Dual-Brain Memory Architecture

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace (original ADR-002, dual-brain). Local paths replaced with placeholders.


**Date:** 2026-04-28  
**Status:** APPROVED  
**Decision:** Integrate GitNexus (Structural Memory) and Qdrant-MCP (Semantic Memory) into a unified, complementary workflow

---

## Problem Statement

The qdrant-memory-mcp project now has two independent memory systems:
- **GitNexus:** Understands code structure (AST, call graphs, symbol relationships)
- **Qdrant-MCP:** Understands architectural intent (ADRs, Drupal wiring, historical decisions)

Neither system can replace the other. A refactor without Qdrant context misses Drupal hook wiring. A Drupal migration without GitNexus misses TypeScript call chain breakage.

---

## Solution: Dual-Brain Workflow

### The Decision Matrix

| Question | Use This Brain | Tool |
|----------|---------------|------|
| "What calls this function?" | GitNexus (Structural) | `gitnexus_impact()` |
| "What does this service.yml wire to?" | Qdrant (Semantic) | `recall_context()` |
| "Which files will break if I change this method?" | GitNexus (Structural) | `gitnexus_impact()` |
| "What was the ADR for this architectural choice?" | Qdrant (Semantic) | `recall_context()` |
| "How does this Drupal hook get invoked?" | Qdrant (Semantic) | `recall_context()` |
| "What is the call chain for this TypeScript class?" | GitNexus (Structural) | `gitnexus_context()` |
| "What dynamically-loaded plugins depend on this?" | Qdrant (Semantic) | `recall_context()` |

### Brain 1: GitNexus (Structural Memory)

**What it does:** Maps the exact Abstract Syntax Tree (AST) of the codebase.

**When to use it:** Use GitNexus impact and context tools whenever modifying PHP, TypeScript, or JavaScript code. Use it to find explicit function call chains, class dependencies, and exactly which files will break if you change a method signature.

**Limitations:** Does NOT understand YAML routing, Drupal Hooks, or dynamically loaded plugins.

### Brain 2: Qdrant-MCP (Semantic Memory)

**What it does:** Stores architectural decisions, documentation, and non-code context.

**When to use it:** Use `recall_context` to retrieve Drupal architectural wiring (like `*.services.yml` mappings), hook implementations, project rules, and historical ADRs. Use `memorize_context` when you discover a new "Drupal magic" connection that GitNexus cannot see.

---

## Implementation

### Files Updated

1. **AGENTS.md** (project-local) — Added Qdrant Dual-Brain section
2. **CLAUDE.md** (project-local) — Added Qdrant Dual-Brain section
3. **~/.roo/rules-architect/memory.md** (global) — Added GitNexus Structural Analysis section
4. **~/.roo/rules-code/memory.md** (global) — Added GitNexus Pre-Edit Protocol section

### Mandatory Workflows

#### Before ANY code edit:
1. `gitnexus_impact({target: "symbolName", direction: "upstream"})` — structural blast radius
2. `recall_context(project=PROJECT_NAME, query="context about this symbol/module")` — semantic context

#### After discovering Drupal wiring GitNexus cannot see:
```
memorize_context(
  project=PROJECT_NAME,
  content="## Drupal Hook Discovery\n[describe the hook/service wiring]",
  tags=["drupal", "hook", "semantic-gap"]
)
```

---

## Benefits

✅ **Comprehensive Code Safety** — Catch both structural and semantic issues before changes  
✅ **Drupal-Aware Refactoring** — Understand hook wiring alongside call chains  
✅ **Reduced Regressions** — Two independent verification systems catch different classes of bugs  
✅ **Better Documentation** — Architectural decisions are preserved in Qdrant  
✅ **Cross-Project Consistency** — Global rules apply to all projects using Roo Code

---

## Constraints & Limitations

- GitNexus only available in projects indexed with `npx gitnexus analyze`
- GitNexus cannot understand YAML routing or Drupal hooks
- Qdrant cannot understand explicit call chains or symbol dependencies
- Both systems must be used in tandem for maximum safety

---

## References

- **MCP Configuration:** `~/Library/Application Support/Code/User/mcp.json`
- **Project Rules:** `AGENTS.md`, `CLAUDE.md`
- **Global Rules:** `~/.roo/rules-architect/memory.md`, `~/.roo/rules-code/memory.md`
- **Integration Guide:** `.ai-memory/GITNEXUS_MCP_INTEGRATION.md`

---

**Approved by:** Architecture Review  
**Implementation Date:** 2026-04-28  
**Status:** ACTIVE
