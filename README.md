# agent-brain-kit

A reusable agent framework with two memory systems and a set of mode rules and skills:

- **Qdrant semantic memory** through the `qdrant-memory` MCP server (`memorize_context`, `recall_context`)
- **GitNexus structural memory** for call graphs and blast radius
- **Mode rules** for Zoo Code and Roo Code (`agent/rules-*`), plus slash commands (`agent/commands`)
- **Skills** for Claude Code (`skills/core`)
- **ADRs** kept as Markdown in git and loaded into Qdrant as `core:adr`

The kit holds only content that applies to any project. Org and client content lives in overlay
repos (see [ADR-015](docs/adr/0015-layered-core-and-overlays.md)).

```
agent-brain-kit          core, this repo                      core:adr
myorg-agent-overlay       org layer (shared with colleagues)          myorg:adr
client-agent-overlay       client layer (one engagement)       client:*, client:registry, client:adr
```

## Quick start for a new project

```bash
git clone <agent-brain-kit> ~/apps/agent-brain-kit
cd ~/apps/agent-brain-kit
cp agent/.env.example agent/.env          # fill in what you use
make up                                   # Qdrant, Ollama, Prometheus, Grafana
docker exec ollama-local ollama pull nomic-embed-text   # first run only
make build                                # MCP server
make seed-core                            # core ADRs -> core:adr
make link-core-skills                     # skills/core -> ~/.claude/skills

# wire a repo in
scripts/init-project.sh ~/apps/my-repo --namespace acme:web:portal \
    --ignore drupal11 --overlay ../acme-agent-overlay
```

Register the server with your agent using `templates/mcp.json` (replace `__KIT_ROOT__`). Keep
`BRAIN_DEFAULT_INCLUDE=core:adr,{org}:adr` so every recall also returns core and org decisions.

## Namespaces

`{org}:{domain}:{project}` or `{org}:{domain}`, lowercase (ADR-009).

| Namespace | Holds | Source of truth |
|---|---|---|
| `core:adr` | Decisions for any project | `docs/adr/*.md` in this repo |
| `{org}:adr` | Decisions for one organization | that org's overlay `adr/` |
| `{org}:registry` | Relationship map and runtime contracts | that overlay's `registry/` |
| `{org}:{domain}:{project}` | One repo's working memory | Qdrant (agents write it) |

`recall_context` accepts `include: [...]` and `doc_type: "adr"` in addition to `project`.
`memorize_context` accepts `doc_type` and `scope`, and now stores a `doc_id` so chunks can be
reassembled later.

## Moving memory out of an existing Qdrant brain

Run these on the machine where Qdrant is listening. Nothing here writes to existing namespaces.

```bash
# 1. dump payloads (no vectors)
make brain-export

# 2. reassemble chunks and sort into layers; list client overlays first
make brain-triage OVERLAYS="../client-agent-overlay ../myorg-agent-overlay"
open brain-export/triage/report.md

# 3. pull ADRs into review inboxes
python3 scripts/brain/extract_adrs.py brain-export/triage/documents.jsonl --scope core
python3 scripts/brain/extract_adrs.py brain-export/triage/documents.jsonl \
    --scope myorg-agent-overlay --out ../myorg-agent-overlay/adr/_inbox
python3 scripts/brain/extract_adrs.py brain-export/triage/documents.jsonl \
    --scope client-agent-overlay --out ../client-agent-overlay/adr/_inbox
python3 scripts/brain/extract_adrs.py brain-export/triage/documents.jsonl \
    --scope client-agent-overlay --project shared:registry --all \
    --out ../client-agent-overlay/registry/_inbox

# 4. review each inbox file, rewrite client examples in anything going to core,
#    then move it out of _inbox/ and seed
make seed-core
python3 scripts/brain/seed_adrs.py ../myorg-agent-overlay/adr --namespace myorg:adr --prune
python3 scripts/brain/seed_adrs.py ../client-agent-overlay/adr --namespace client:adr --prune
python3 scripts/brain/seed_adrs.py ../client-agent-overlay/registry --namespace client:registry --doc-type registry --prune
```

A generic ADR written with client examples will triage into the client layer, because it matches
that client's markers. Check the "Hits" column in `report.md`. If the decision itself is generic,
rewrite the examples (use `acme`) and put it in core. ADR-009 in this repo was handled that way.

## Sorting skills

```bash
python3 scripts/brain/classify_skills.py ~/path/to/skills \
    --overlay ../client-agent-overlay --overlay ../myorg-agent-overlay --csv skills.csv
```

Then copy each skill into `skills/core/` or the overlay's `skills/`. A skill that is mostly generic
with a few org hits usually splits well: logic in core, config in the overlay.

Client skills are linked per repo by `init-project.sh`, so they only load in that client's repos.

## Guardrails

- `make leak-scan OVERLAYS="../client-agent-overlay ../myorg-agent-overlay"` before every push of core
  or the org overlay. CI runs the same scan with patterns from the `LEAK_MARKERS` secret.
- Never copy `qdrant_data/` or `ollama_data/` between projects. Re-seed from Markdown instead.
- `markers.txt` files contain client identifiers. They stay in their overlay repo.

## Layout

```
mcp-server/            MCP server (TypeScript)
docker-compose.yml     Qdrant, Ollama, Prometheus, Grafana
monitoring/            Prometheus and Grafana config
agent/rules-*/         mode rules (memory protocol, 3SV, cross-project init)
agent/commands/        slash commands
skills/core/           generic skills
docs/adr/              core ADRs (source of truth for core:adr)
templates/             qdrant CLAUDE.md block, gitnexusignore templates, GitNexus skills, mcp.json
scripts/brain/         export, triage, extract, seed, classify, leak scan
scripts/init-project.sh
launchd/ systemd/      auto-start (paths filled in by the setup scripts)
```

License: GPL-3.0.
