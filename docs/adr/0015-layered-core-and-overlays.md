---
id: ADR-015
title: "Layered Framework: Reusable Core Plus Org and Client Overlays"
status: proposed
date: 2026-11-30
scope: core
source_namespace: core:adr
tags: [adr, architecture, reuse, memory, skills, packaging]
---

# ADR-015: Layered Framework, Reusable Core Plus Org and Client Overlays

**Date:** 2026-11-30
**Status:** PROPOSED
**Author:** dschmidt
**Amends:** ADR-009 (registry location)

## Context

The agent framework (Qdrant semantic memory, GitNexus structural memory, mode rules, custom skills,
slash commands) grew inside one client engagement. Skills, rules, ADRs and Qdrant namespaces mixed
three kinds of content:

1. Patterns that apply to any project (dual-brain workflow, hierarchical naming, retry logic).
2. Content specific to the employer's organization (internal Jira, LLM proxy, timekeeping).
3. Content specific to one client (AWS account IDs, site hostnames, ticket keys, deploy pipelines).

The framework needs to be shared with colleagues on other engagements and reused by the author on
future work, without carrying organization or client content into places it does not belong.

Two practical problems made this harder:

- ADRs existed only as vectors in Qdrant. Vectors are tied to one embedding model (768-dim locally,
  1024-dim in production) and cannot be reviewed in a pull request.
- The relationship map lived in `shared:registry`, so a recall from any org could return one
  client's dependency graph.

## Decision

Split the framework into three layers, each its own git repository:

| Layer | Repo | Holds | Qdrant namespaces |
|---|---|---|---|
| Core | `agent-brain-kit` | MCP server, compose stack, generic rules, generic skills, templates, core ADRs | `core:adr` |
| Org overlay | e.g. `myorg-agent-overlay` | Org skills, org env vars, org ADRs, marker list | `{org}:adr` |
| Client overlay | e.g. `client-agent-overlay` | Client skills, registry, client ADRs, marker list | `{client}:*`, `{client}:registry`, `{client}:adr` |

Rules for the layers:

1. **Markdown is the source of truth for ADRs.** Each ADR is a file with frontmatter
   (`id`, `title`, `status`, `scope`). Qdrant is an index rebuilt from git by `seed_adrs.py`,
   so a new environment re-embeds text with whatever model it runs.
2. **Dependencies point inward only.** Overlays may reference core. Core never references an
   overlay. Client overlays may reference their org overlay.
3. **Every overlay ships a `markers.txt`** listing patterns that identify its content. The triage
   script uses it to sort exported memory, and `leak-scan.sh` uses it in CI to stop that content
   from landing in a lower layer.
4. **The relationship map moves to `{org}:registry`.** This amends ADR-009, which used
   `shared:registry`.
5. **`recall_context` searches several namespaces in one call.** The server adds
   `BRAIN_DEFAULT_INCLUDE` (for example `core:adr,{org}:adr`) to every query, so agents get core
   and org decisions without extra calls.
6. **Client skills are linked per repository** (`<repo>/.claude/skills`), not globally, so they
   only load in that client's repositories. Core skills are linked globally.

## Consequences

**Positive**

- A new project gets the full framework with `init-project.sh` and one seed command.
- ADR changes go through normal code review.
- The embedding model can change without losing decisions.
- Colleagues can adopt core plus their own org overlay without seeing client content.

**Negative**

- Three repositories to keep in step instead of one.
- Generic ADRs written with client examples need a rewrite before they can move to core
  (ADR-009 is the first example).
- Existing points in `shared:registry` must be moved to `{org}:registry` by re-seeding.

## Alternatives considered

- **One repo with folders per layer.** Rejected: sharing the repo shares every layer, and access
  control in git is per repository.
- **Copy the Qdrant volume to new environments.** Rejected: carries every client's content and
  ties the data to one embedding model.
- **Separate Qdrant collections per layer.** Rejected for now: needs one MCP server per
  collection or a multi-collection search path. Namespace filtering already gives isolation.
