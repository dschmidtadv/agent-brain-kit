#!/usr/bin/env bash
#
# init-project.sh - wire a repository into agent-brain-kit
#
#   scripts/init-project.sh <target-repo> --namespace <org:domain:project> [options]
#
# Options
#   --overlay DIR     overlay repo whose skills/ get linked into <target>/.claude/skills (repeatable)
#   --ignore NAME     .gitnexusignore template from templates/gitnexusignore (default: none)
#   --no-gitnexus     skip `gitnexus analyze`
#   --copy-skills     copy overlay skills instead of symlinking (use when committing them)
#   --dry-run         print what would happen
#
# What it does
#   1. Copies a .gitnexusignore template if the repo has none
#   2. Runs `gitnexus analyze` (writes the GitNexus block and skills)
#   3. Writes the Qdrant block into CLAUDE.md and AGENTS.md between
#      <!-- qdrant:start --> / <!-- qdrant:end --> (replaced if present, appended if not)
#   4. Links overlay skills into <target>/.claude/skills so client skills only load in client repos
#   5. Writes <target>/.agent-brain.json and keeps local-only files out of git via .git/info/exclude
#
# Written for macOS /bin/bash 3.2.
set -euo pipefail

KIT="$(cd "$(dirname "$0")/.." && pwd)"
TARGET=""; NAMESPACE=""; IGNORE="none"; RUN_GITNEXUS=1; COPY=0; DRY=0
OVERLAYS=()

while [ $# -gt 0 ]; do
  case "$1" in
    --namespace)   NAMESPACE="$2"; shift ;;
    --overlay)     OVERLAYS+=("$(cd "$2" && pwd)"); shift ;;
    --ignore)      IGNORE="$2"; shift ;;
    --no-gitnexus) RUN_GITNEXUS=0 ;;
    --copy-skills) COPY=1 ;;
    --dry-run)     DRY=1 ;;
    -h|--help)     sed -n '3,22p' "$0"; exit 0 ;;
    -*)            echo "unknown option: $1" >&2; exit 2 ;;
    *)             TARGET="$1" ;;
  esac
  shift
done

[ -n "$TARGET" ] && [ -d "$TARGET" ] || { echo "error: target repo directory required" >&2; exit 2; }
TARGET="$(cd "$TARGET" && pwd)"
echo "$NAMESPACE" | grep -Eq '^[a-z0-9]+(:[a-z0-9][a-z0-9-]*){1,2}$' \
  || { echo "error: --namespace must look like org:domain:project or org:domain (lowercase)" >&2; exit 2; }
ORG="${NAMESPACE%%:*}"

run() { if [ "$DRY" -eq 1 ]; then echo "  [dry-run] $*"; else eval "$@"; fi; }
say() { echo "==> $*"; }

say "target    : $TARGET"
say "namespace : $NAMESPACE (org: $ORG)"

# 1. .gitnexusignore
if [ "$IGNORE" != "none" ]; then
  TPL="$KIT/templates/gitnexusignore/$IGNORE.gitnexusignore"
  [ -f "$TPL" ] || { echo "error: no template $TPL" >&2; exit 2; }
  if [ -f "$TARGET/.gitnexusignore" ]; then
    say ".gitnexusignore exists, leaving it"
  else
    say "copying $IGNORE.gitnexusignore"
    run "cp '$TPL' '$TARGET/.gitnexusignore'"
  fi
fi

# 2. GitNexus index
if [ "$RUN_GITNEXUS" -eq 1 ]; then
  say "indexing with GitNexus"
  if [ -f "$TARGET/.gitnexus/run.cjs" ]; then
    run "(cd '$TARGET' && node .gitnexus/run.cjs analyze) || echo '  warning: gitnexus analyze failed, continuing'"
  elif command -v bunx >/dev/null 2>&1; then
    run "(cd '$TARGET' && bunx gitnexus@latest analyze) || echo '  warning: gitnexus analyze failed, continuing'"
  elif command -v pnpm >/dev/null 2>&1; then
    run "(cd '$TARGET' && pnpm dlx gitnexus@latest analyze) || echo '  warning: gitnexus analyze failed, continuing'"
  else
    run "(cd '$TARGET' && npx -y gitnexus@latest analyze) || echo '  warning: gitnexus analyze failed, continuing'"
  fi
fi
if [ ! -d "$TARGET/.claude/skills/gitnexus-guide" ]; then
  say "adding fallback GitNexus skills"
  run "mkdir -p '$TARGET/.claude/skills' && cp -R '$KIT/templates/gitnexus-skills/'* '$TARGET/.claude/skills/'"
fi

# 3. Qdrant block in CLAUDE.md and AGENTS.md
say "writing Qdrant block to CLAUDE.md and AGENTS.md"
if [ "$DRY" -eq 0 ]; then
  python3 - "$KIT/templates/qdrant-block.md" "$TARGET" "$NAMESPACE" "$ORG" <<'PY'
import re, sys
from pathlib import Path
tpl, target, ns, org = sys.argv[1:]
block = Path(tpl).read_text().replace("{{NAMESPACE}}", ns).replace("{{ORG}}", org).strip() + "\n"
for name in ("CLAUDE.md", "AGENTS.md"):
    p = Path(target) / name
    s = p.read_text() if p.exists() else ""
    pat = re.compile(r"<!-- qdrant:start -->.*?<!-- qdrant:end -->\n?", re.S)
    s = pat.sub(lambda _: block, s) if pat.search(s) else (s.rstrip() + "\n\n" + block if s.strip() else block)
    p.write_text(s)
    print(f"    {p}")
PY
fi

# 4. Overlay skills, project-scoped
EXCLUDES=".agent-brain.json"
for ov in ${OVERLAYS[@]+"${OVERLAYS[@]}"}; do
  [ -d "$ov/skills" ] || continue
  say "skills from $(basename "$ov")"
  for skill in "$ov"/skills/*/; do
    [ -f "$skill/SKILL.md" ] || continue
    name="$(basename "$skill")"
    dest="$TARGET/.claude/skills/$name"
    if [ -e "$dest" ] || [ -L "$dest" ]; then
      echo "    exists, skipping: $name"; continue
    fi
    run "mkdir -p '$TARGET/.claude/skills'"
    if [ "$COPY" -eq 1 ]; then
      run "cp -R '${skill%/}' '$dest'"
    else
      run "ln -s '${skill%/}' '$dest'"
      EXCLUDES="$EXCLUDES .claude/skills/$name"
    fi
    echo "    $name"
  done
done

# 5. Project config + local excludes
say "writing .agent-brain.json"
if [ "$DRY" -eq 0 ]; then
  python3 - "$TARGET" "$NAMESPACE" "$ORG" "$KIT" ${OVERLAYS[@]+"${OVERLAYS[@]}"} <<'PY'
import json, sys, datetime
from pathlib import Path
target, ns, org, kit, *overlays = sys.argv[1:]
cfg = {"namespace": ns, "org": org, "include": ["core:adr", f"{org}:adr"],
       "registry": f"{org}:registry", "kit": kit, "overlays": overlays,
       "initialized": datetime.date.today().isoformat()}
Path(target, ".agent-brain.json").write_text(json.dumps(cfg, indent=2) + "\n")
PY
  if [ -d "$TARGET/.git" ]; then
    EX="$TARGET/.git/info/exclude"; mkdir -p "$(dirname "$EX")"; touch "$EX"
    for e in $EXCLUDES; do grep -qxF "$e" "$EX" || echo "$e" >> "$EX"; done
  fi
fi

cat <<EOF

Done. Next:
  1. Store this project's manifest (dependencies and contracts) once:
       memorize_context(project="$NAMESPACE", tags=["manifest"], doc_type="manifest", content="...")
  2. Make sure the MCP server has BRAIN_DEFAULT_INCLUDE=core:adr,{org}:adr
  3. If $ORG has a registry, seed it from its overlay:
       python3 $KIT/scripts/brain/seed_adrs.py <overlay>/registry --namespace $ORG:registry --doc-type registry
EOF
