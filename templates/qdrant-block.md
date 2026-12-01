<!-- qdrant:start -->
# Qdrant-MCP — Semantic Memory

This project uses Qdrant as its semantic memory bank. Use `recall_context` and `memorize_context` to retrieve and store architectural decisions, Drupal wiring, and non-code context.

## This project's namespaces

| Namespace | What lives there |
|---|---|
| `{{NAMESPACE}}` | This repository's memory. Use it as `project` in every `memorize_context` and `recall_context` call. |
| `{{ORG}}:registry` | Relationship map and runtime contracts for the `{{ORG}}` project group |
| `{{ORG}}:adr` | Decisions that apply to every `{{ORG}}` project |
| `core:adr` | Decisions that apply to any project using agent-brain-kit |

`core:adr` and `{{ORG}}:adr` are searched automatically when the server sets
`BRAIN_DEFAULT_INCLUDE=core:adr,{org}:adr`. Pass `include=[...]` to search other namespaces.

Never store content from another organization or client in this namespace.

## The Dual-Brain Decision Matrix

You have two memory systems. Use them in tandem — never in isolation.

| Question | Use This Brain | Tool |
|----------|---------------|------|
| "What calls this function?" | GitNexus (Structural) | `gitnexus_impact()` |
| "What does this service.yml wire to?" | Qdrant (Semantic) | `recall_context()` |
| "Which files will break if I change this method?" | GitNexus (Structural) | `gitnexus_impact()` |
| "What was the ADR for this architectural choice?" | Qdrant (Semantic) | `recall_context()` |
| "How does this Drupal hook get invoked?" | Qdrant (Semantic) | `recall_context()` |
| "What is the call chain for this TypeScript class?" | GitNexus (Structural) | `gitnexus_context()` |
| "What dynamically-loaded plugins depend on this?" | Qdrant (Semantic) | `recall_context()` |

## Brain 1: GitNexus (Structural Memory)

**What it does:** Maps the exact Abstract Syntax Tree (AST) of the codebase.

**When to use it:** Use GitNexus impact and context tools whenever modifying PHP, TypeScript, or JavaScript code. Use it to find explicit function call chains, class dependencies, and exactly which files will break if you change a method signature.

**Limitations:** Does NOT understand YAML routing, Drupal Hooks, or dynamically loaded plugins.

## Brain 2: Qdrant-MCP (Semantic Memory)

**What it does:** Stores architectural decisions, documentation, and non-code context.

**When to use it:** Use `recall_context` to retrieve Drupal architectural wiring (like `*.services.yml` mappings), hook implementations, project rules, and historical ADRs. Use `memorize_context` when you discover a new "Drupal magic" connection that GitNexus cannot see.

## Mandatory Dual-Brain Workflow

### Before ANY code edit:
1. `gitnexus_impact({target: "symbolName", direction: "upstream"})` — structural blast radius
2. `recall_context(project="{{NAMESPACE}}", query="context about this symbol/module")` — semantic context

### After discovering Drupal wiring GitNexus cannot see:
```
memorize_context(
  project="{{NAMESPACE}}",
  content="## Drupal Hook Discovery\n[describe the hook/service wiring]",
  tags=["drupal", "hook", "semantic-gap"]
)
```

### When to use ONLY GitNexus:
- Pure TypeScript/JavaScript refactors with no Drupal hooks
- Renaming symbols: always use `gitnexus_rename()`, never find-and-replace

### When to use ONLY Qdrant:
- Retrieving ADRs and historical decisions
- Understanding YAML service definitions
- Loading project rules at task start

<!-- qdrant:end -->
