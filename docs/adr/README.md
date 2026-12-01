# Architecture Decision Records (core)

ADRs in this folder apply to any project that uses the kit. They are seeded into Qdrant under the
`core:adr` namespace:

```bash
python3 scripts/brain/seed_adrs.py docs/adr --namespace core:adr --prune
```

## Rules for core ADRs

- No client or org names, account IDs, hostnames, ticket keys or internal URLs. Use the fictional
  `acme` org for examples. `scripts/brain/leak_scan.py` enforces this in CI.
- Every file starts with frontmatter (see `TEMPLATE.md`). Files without a `title` are skipped.
- Number sequentially. Never reuse a number; mark replaced ADRs `superseded` and link the new one.
- Folders starting with `_` (such as `_inbox/`) are never seeded.

## Index

The first fourteen were exported from the original Qdrant brain on 2026-12-01 and renumbered,
because the originals reused numbers (two ADR-002s, two ADR-003s) and mixed in date-based IDs.
Each file keeps its `original_id` in frontmatter and a provenance note.

| ID | Title | Status | Original ID |
|---|---|---|---|
| ADR-001 | Local Memory Infrastructure: Qdrant and Ollama on Docker Compose | accepted | ADR-001 |
| ADR-002 | Hybrid MCP Memory Server | accepted | ADR-002 (MCP server) |
| ADR-003 | Migration Script Embedding Strategy | accepted | ADR-006 |
| ADR-004 | Dual-Brain Memory Architecture | accepted | ADR-002 (dual-brain) |
| ADR-005 | GitNexus MCP Server Registration | accepted | ADR-003 (GitNexus) |
| ADR-006 | Qdrant Client API Fix: client.search() Instead of client.query() | superseded by ADR-012 | ADR 007 |
| ADR-007 | Qdrant Error Handling and Retry Logic | accepted (partly built) | unnumbered |
| ADR-008 | JIRA Manager Skill: CLI-First Architecture | accepted | ADR-005 |
| ADR-009 | Cross-Project Memory Architecture with Hierarchical Naming | proposed, amended by ADR-015 | ADR-003 (cross-project) |
| ADR-010 | recall_context "Bad Request" Root Cause Investigation | resolved | ADR-004 |
| ADR-011 | MCP Tool Optimization: 145 to 72 Tools | accepted | unnumbered |
| ADR-012 | Replace QdrantClient with Axios REST API | accepted | ADR-2026-05-19 |
| ADR-013 | AWS Agent Toolkit Integration via MCP Proxy | accepted | ADR-2026-05-22 |
| ADR-014 | MCP Proxy Timeout: Restore Schema Flattener for FastMCP Servers | accepted | ADR-2026-05-22 |
| ADR-015 | Layered Framework: Reusable Core Plus Org and Client Overlays | proposed | new |

## Not imported

Session logs, test reports and implementation summaries from the `qdrant-memory-mcp` namespace
stay in Qdrant as project history. They describe how the framework was built, not decisions a new
project needs.
