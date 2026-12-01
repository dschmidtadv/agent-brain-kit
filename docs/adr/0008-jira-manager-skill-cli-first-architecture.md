---
id: ADR-008
title: "JIRA Manager Skill: CLI-First Architecture"
status: accepted
date: 2026-04-29
scope: core
original_id: ADR-005
tags: [adr, jira-manager, skills]
---

# ADR-008: JIRA Manager Skill: CLI-First Architecture

> **Provenance:** Exported from the `.roo` Qdrant namespace (original ADR-005). Ticket keys in examples replaced with `PROJ-123`.


## Decision
Refactor the JIRA Manager skill from an inline-code-generation pattern to a CLI-first reusable script pattern.

## Problem
- SKILL.md instructs AI to generate inline Python code blocks (40+ lines of boilerplate) per operation
- `scripts/jira_client.py` exists with full OOP implementation but is NEVER referenced by SKILL.md
- `jira_client.py` uses `requests` library but SKILL.md claims stdlib-only
- No CLI entrypoint — cannot call from terminal without writing wrapper code
- No templates — AI must specify all fields every time

## Solution Architecture

### New File Structure
```
skills/jira-manager/
├── SKILL.md                    # Updated: CLI-first, references scripts
├── scripts/
│   ├── jira_client.py          # REWRITTEN: stdlib urllib + argparse CLI
│   └── jira_config.py          # NEW: .env loader + config validation
├── templates/
│   ├── bug.json                # Issue template
│   ├── task.json
│   ├── story.json
│   └── epic.json
└── references/
    ├── jql-patterns.md
    ├── custom-fields.md
    └── workflow-states.md
```

### CLI Commands
```bash
python3 skills/jira-manager/scripts/jira_client.py check
python3 skills/jira-manager/scripts/jira_client.py create --project PROJ --type Bug --summary "..." --priority High
python3 skills/jira-manager/scripts/jira_client.py create --template templates/bug.json --summary "..."
python3 skills/jira-manager/scripts/jira_client.py get PROJ-123
python3 skills/jira-manager/scripts/jira_client.py update PROJ-123 --priority Critical
python3 skills/jira-manager/scripts/jira_client.py comment PROJ-123 --body "..."
python3 skills/jira-manager/scripts/jira_client.py transition PROJ-123 --to "In Progress"
python3 skills/jira-manager/scripts/jira_client.py transitions PROJ-123
python3 skills/jira-manager/scripts/jira_client.py search --jql '...' --max 20
python3 skills/jira-manager/scripts/jira_client.py link PROJ-123 PROJ-456 --type "relates to"
python3 skills/jira-manager/scripts/jira_client.py bulk-transition --jql '...' --to "Done"
```

### Template System
Templates use ${ENV_VAR} substitution. Example bug.json:
```json
{
  "project": "${JIRA_PROJECT_KEY}",
  "issuetype": "Bug",
  "priority": "High",
  "labels": ["automated"],
  "fields": {}
}
```

## Design Principles
1. Single Source of Truth — jira_client.py is canonical; SKILL.md references it
2. CLI-First — every operation callable via terminal, no wrapper scripts needed
3. Stdlib-Only — remove requests dependency, use urllib throughout
4. Zero-Boilerplate — AI calls CLI, no inline Python generation
5. Composable — Unix philosophy, matches generate-skill pattern

## Files to Create/Modify
1. REWRITE: skills/jira-manager/scripts/jira_client.py
2. CREATE: skills/jira-manager/scripts/jira_config.py
3. CREATE: skills/jira-manager/templates/bug.json
4. CREATE: skills/jira-manager/templates/task.json
5. CREATE: skills/jira-manager/templates/story.json
6. CREATE: skills/jira-manager/templates/epic.json
7. CREATE: skills/jira-manager/references/jql-patterns.md
8. CREATE: skills/jira-manager/references/custom-fields.md
9. CREATE: skills/jira-manager/references/workflow-states.md
10. REWRITE: skills/jira-manager/SKILL.md

## Status: APPROVED — Ready for implementation
## Date: 2026-04-29
