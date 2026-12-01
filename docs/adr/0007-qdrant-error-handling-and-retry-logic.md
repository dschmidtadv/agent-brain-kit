---
id: ADR-007
title: "Qdrant Error Handling and Retry Logic"
status: accepted
date: 2026-04-28
scope: core
original_id: (unnumbered)
tags: [adr, qdrant, resilience, retry]
---

# ADR-007: Qdrant Error Handling and Retry Logic

> **Provenance:** Exported from the `qdrant-memory-mcp` Qdrant namespace (the longer of two stored copies). **As built in the kit:** retry with exponential backoff wraps `recall_context` only (`handleRecallContextWithRetry` in `mcp-server/src/tools.ts`, 3 attempts, transient errors only). The `retry.ts` module and env-var configuration proposed below were not implemented.


**Date:** 2026-04-28  
**Status:** Planning Complete (Ready for Implementation)  
**Phase:** Phase 7 - Qdrant Memory Optimization  
**Author:** Architecture Review (Architect Mode)  
**Reviewers:** TBD (Code Mode Implementation)

---

## 1. Context & Problem Statement

### Current State
The Qdrant database wrapper ([`mcp-server/src/qdrant.ts`](mcp-server/src/qdrant.ts)) currently implements a **bare error propagation pattern** with zero retry logic:

```typescript
try {
  // Qdrant operation
} catch (error) {
  console.error('Failed to ...:', error);
  throw error;  // ← Immediate rethrow, no retry
}
```

### Failure Modes

#### 1. **Startup Failure (Critical)**
- `initializeQdrant()` is called by `main()` during server startup
- Any Qdrant connection failure during init causes the entire MCP server process to crash
- The stdio transport is severed, disconnecting Claude Desktop
- No automatic recovery mechanism exists

#### 2. **Transient Network Failures**
- Production runs on AWS Fargate with Qdrant on EFS
- Network partitions between Fargate tasks and EFS are a documented failure mode
- A single transient blip causes `memorize_context` or `recall_context` tool calls to fail hard
- No exponential backoff or jitter to prevent thundering herd

#### 3. **Live Incident Evidence**
- The `recall_context` MCP tool is currently returning `Bad Request` on all queries
- Qdrant REST API is healthy (`/healthz` passes, collections exist)
- The failure is in the MCP tool layer — consistent with fragile error propagation

### Impact
- **Reliability:** MCP server is fragile to transient network issues
- **User Experience:** Tool calls fail hard instead of retrying gracefully
- **Production Risk:** Fargate deployments are vulnerable to EFS network blips

---

## 2. Architectural Constraints

### Blast Radius Analysis (GitNexus)
- **Risk Level:** LOW
- **Direct Dependents:** 2 files
  - [`mcp-server/src/tools.ts`](mcp-server/src/tools.ts) — imports `upsertVectors()` and `searchVectors()`
  - [`mcp-server/src/index.ts`](mcp-server/src/index.ts) — imports `initializeQdrant()`
- **No d=2 or d=3 dependents** — scope is contained

### Module-Level Singleton Constraint
```typescript
const client = new QdrantClient({ url: QDRANT_URL });  // ← Instantiated once at module load
```

**Implication:** Retry logic must wrap **call sites**, not attempt to recreate the client reference. This maintains the LOW blast radius.

### Exported Functions (Targets for Retry Wrapping)

| Function | Caller | Priority | Current Pattern |
|---|---|---|---|
| `initializeQdrant()` | `main()` in `index.ts` | **Highest** | `try/catch → rethrow` |
| `upsertVectors(vectors)` | `handleMemorizeContext()` in `tools.ts` | High | `try/catch → rethrow` |
| `searchVectors(query, project, limit?, tags?)` | `handleRecallContext()` in `tools.ts` | High | `try/catch → rethrow` |

---

## 3. Proposed Solution

### Design Pattern: Exponential Backoff with Jitter

Wrap each exported function with a retry decorator that implements:
- **Exponential backoff:** `delay = baseDelay * (2 ^ attempt)`
- **Jitter:** `delay += random(0, jitter)`
- **Max retries:** Configurable per function (default: 3)
- **Max total time:** Configurable per function (default: 30 seconds)

### Implementation Strategy

#### Step 1: Create Retry Utility Module
**File:** `mcp-server/src/retry.ts` (new)

```typescript
interface RetryConfig {
  maxRetries: number;
  baseDelayMs: number;
  maxDelayMs: number;
  jitterMs: number;
}

export async function withRetry<T>(
  fn: () => Promise<T>,
  config: RetryConfig,
  label: string
): Promise<T> {
  // Exponential backoff with jitter
  // Log each attempt
  // Throw after max retries exceeded
}
```

#### Step 2: Update `qdrant.ts`
Wrap each exported function:

```typescript
export async function initializeQdrant(): Promise<void> {
  return withRetry(
    async () => {
      // Current implementation
    },
    {
      maxRetries: 5,
      baseDelayMs: 500,
      maxDelayMs: 10000,
      jitterMs: 1000
    },
    'initializeQdrant'
  );
}
```

#### Step 3: Update Callers (if needed)
- `main()` in `index.ts` — may add startup timeout
- `handleMemorizeContext()` in `tools.ts` — may add tool-level timeout
- `handleRecallContext()` in `tools.ts` — may add tool-level timeout

### Configuration

**Environment Variables (optional):**
```bash
QDRANT_RETRY_MAX_RETRIES=3
QDRANT_RETRY_BASE_DELAY_MS=500
QDRANT_RETRY_MAX_DELAY_MS=10000
QDRANT_RETRY_JITTER_MS=1000
```

**Defaults (if env vars not set):**
- `initializeQdrant()`: 5 retries, 500ms base, 10s max, 1s jitter
- `upsertVectors()`: 3 retries, 500ms base, 5s max, 500ms jitter
- `searchVectors()`: 3 retries, 500ms base, 5s max, 500ms jitter

---

## 4. Benefits

✅ **Resilience to Transient Failures** — Automatic retry with exponential backoff  
✅ **Startup Hardening** — `initializeQdrant()` can survive temporary Qdrant unavailability  
✅ **Production-Ready** — Handles Fargate ↔ EFS network blips gracefully  
✅ **Contained Scope** — Only 2 files affected, LOW blast radius  
✅ **Observability** — Retry attempts logged for debugging  
✅ **Configurable** — Retry parameters tunable per function and environment  

---

## 5. Risks & Mitigations

| Risk | Mitigation |
|---|---|
| Retry loop masks underlying issues | Log all retry attempts; alert on repeated failures |
| Exponential backoff delays tool responses | Set reasonable max delays (5-10s); document in tool descriptions |
| Jitter adds unpredictability | Use bounded jitter; document retry behavior in ADR |
| Singleton client may be in bad state | Retry wraps call sites, not client; client state is preserved |

---

## 6. Testing Strategy

### Unit Tests
- Test `withRetry()` with mock functions that fail N times then succeed
- Test exponential backoff calculation
- Test jitter bounds
- Test max retries exceeded

### Integration Tests
- Simulate Qdrant unavailability (stop container, then restart)
- Verify `initializeQdrant()` retries and succeeds
- Verify `upsertVectors()` and `searchVectors()` retry on transient failures

### Load Tests
- Verify jitter prevents thundering herd under high concurrency
- Measure retry latency impact on tool response times

---

## 7. Rollout Plan

### Phase 1: Implementation (Code Mode)
1. Create `mcp-server/src/retry.ts` with `withRetry()` utility
2. Update `mcp-server/src/qdrant.ts` to wrap exported functions
3. Add unit tests in `tests/`
4. Update `README.md` with retry configuration documentation

### Phase 2: Validation (QA Mode)
1. Run integration tests against local Qdrant
2. Simulate network failures and verify retry behavior
3. Verify no regressions in normal operation

### Phase 3: Deployment (DevOps Mode)
1. Merge feature branch to `main`
2. Deploy to staging environment
3. Monitor `recall_context` and `memorize_context` tool success rates
4. Deploy to production

### Phase 4: Monitoring (SRE Mode)
1. Add Prometheus metrics for retry attempts
2. Add alerts for repeated failures (> 5 retries in 5 minutes)
3. Document retry behavior in runbooks

---

## 8. Success Criteria

- ✅ `initializeQdrant()` survives 5-second Qdrant outage during startup
- ✅ `upsertVectors()` and `searchVectors()` retry on transient failures
- ✅ No regressions in normal operation (success on first attempt)
- ✅ Retry attempts logged and observable
- ✅ `recall_context` MCP tool becomes functional (incident resolved)
- ✅ All unit and integration tests pass
- ✅ Production deployment shows improved tool success rates

---

## 9. References

- **Resident Cache:** [`ROO_CODE_CONTEXT.md`](../../ROO_CODE_CONTEXT.md) — Architecture details, Phase 7 planning
- **Structural Analysis:** GitNexus impact analysis on `mcp-server/src/qdrant.ts` (LOW risk, 2 dependents)
- **Related ADRs:** Global Rules with Dynamic Project Detection (2026-04-23)
- **Implementation Files:**
  - [`mcp-server/src/qdrant.ts`](../../mcp-server/src/qdrant.ts) — Target for retry wrapping
  - [`mcp-server/src/tools.ts`](../../mcp-server/src/tools.ts) — Callers of `upsertVectors()` and `searchVectors()`
  - [`mcp-server/src/index.ts`](../../mcp-server/src/index.ts) — Caller of `initializeQdrant()`

---

## 10. Approval & Sign-Off

| Role | Status | Date |
|---|---|---|
| Architecture Review | ✅ Approved | 2026-04-28 |
| Code Review | ⏳ Pending | TBD |
| QA Review | ⏳ Pending | TBD |
| DevOps Review | ⏳ Pending | TBD |

---

**Next Step:** Create `feature/qdrant-error-handling-retry` branch via `git-ops` mode, then delegate implementation to `code` mode.
