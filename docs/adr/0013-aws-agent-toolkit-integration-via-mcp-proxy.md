---
id: ADR-013
title: "AWS Agent Toolkit Integration via MCP Proxy"
status: accepted
date: 2026-05-22
scope: core
original_id: ADR-2026-05-22
tags: [adr, aws, mcp-proxy]
---

# ADR-013: AWS Agent Toolkit Integration via MCP Proxy

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace. Stored as PROPOSED; a later memory flush (2026-06-26) records it as IMPLEMENTED.


**Status:** PROPOSED  
**Date:** 2026-05-22  

## Decision Summary

Integrate the AWS Agent Toolkit (awslabs/mcp) into the Three-Brain Architecture by adding individual AWS MCP servers as upstreams to the existing `mcp-proxy` aggregator (`@arvoretech/mcp-proxy`).

## Key Findings

1. **Monolithic `awslabs.core-mcp-server` is YANKED** — reason: "load individual MCPs". AWS has decomposed into 46 individual focused MCP servers.

2. **Transport: Via `mcp-proxy` (STRONGLY FAVORED)** — Do NOT add a direct `mcp_settings.json` entry. Add as upstreams in `MCP_PROXY_UPSTREAMS` JSON array.

3. **`agent/mcp-tool-filter.json` already has `aws-core` allowlist** — pre-planned, needs to be split into per-server entries.

## Selected Packages (Phased)

### Phase 1 (Core Observability)
- `awslabs.ecs-mcp-server` → modes: `aws-engineer`, `sre`
- `awslabs.cloudwatch-mcp-server` → modes: `aws-engineer`, `sre`
- `awslabs.aws-documentation-mcp-server` → all AWS modes

### Phase 2 (Infrastructure)
- `awslabs.cfn-mcp-server` → `cloud-architect`, `devops-engineer`
- `awslabs.cdk-mcp-server` → `cloud-architect`, `devops-engineer`
- `awslabs.lambda-mcp-server` → `aws-engineer`, `devops-engineer`
- `awslabs.iam-mcp-server` → `security-review`, `cloud-architect`

### Phase 3 (Advanced)
- `awslabs.cloudwatch-appsignals-mcp-server` → `sre`, `performance-engineer`
- `awslabs.cost-explorer-mcp-server` → `cloud-architect`
- `awslabs.well-architected-security-mcp-server` → `security-review`, `compliance-reviewer`

## Upstream Config Pattern

```json
{
  "name": "aws-ecs",
  "command": "uvx",
  "args": ["awslabs.ecs-mcp-server@latest"],
  "env": {
    "AWS_PROFILE": "${AWS_PROFILE}",
    "AWS_REGION": "${AWS_REGION}",
    "FASTMCP_LOG_LEVEL": "ERROR"
  }
}
```

## Critical Notes
- `FASTMCP_LOG_LEVEL=ERROR` required to suppress stdio pollution
- `uvx` ephemeral execution — no global Python install
- AWS credentials from shell environment (consistent with existing `.env` pattern)
- Full ADR: `.ai-memory/ADR-2026-05-22-aws-agent-toolkit-integration.md`
- GitHub: https://github.com/awslabs/mcp
- Docs: https://awslabs.github.io/mcp/
