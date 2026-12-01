#!/usr/bin/env python3
r"""Suggest which layer each skill belongs in (core, org overlay, client overlay).

    python3 scripts/brain/classify_skills.py ~/path/to/skills \
        --overlay ../client-agent-overlay --overlay ../myorg-agent-overlay

A skill is any folder containing SKILL.md. Every text file inside it is
scanned against each overlay's markers.txt (client overlays first). The first
overlay with a hit wins; no hits means core. Skills that are core except for a
few hits are often worth splitting: keep the logic in core and move the
org- or client-specific config into the overlay.

Writes a Markdown table to stdout and, with --csv, a CSV for sorting.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

from common import layer_name, load_markers, marker_hits

TEXT_EXT = {".md", ".py", ".sh", ".js", ".ts", ".json", ".yml", ".yaml", ".txt", ".toml", ".php", ".cjs", ".mjs", ""}
SCRUB = re.compile(r"/Users/[A-Za-z0-9._-]+/|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}|\bxox[abprs]-")
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "pending-tickets"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("skills_dir", nargs="+")
    ap.add_argument("--overlay", action="append", default=[])
    ap.add_argument("--csv")
    args = ap.parse_args()

    layers, _ = load_markers(args.overlay)
    order = [layer_name(p) for p in args.overlay]
    rows = []
    for root in args.skills_dir:
        for skill_md in sorted(Path(root).expanduser().rglob("SKILL.md")):
            skill = skill_md.parent
            if any(part in SKIP_DIRS for part in skill.parts):
                continue
            hits: dict[str, set] = {}
            files_with_hits: dict[str, set] = {}
            scrub: set = set()
            for f in skill.rglob("*"):
                if not f.is_file() or f.suffix not in TEXT_EXT or any(p in SKIP_DIRS for p in f.parts):
                    continue
                if f.name == ".env" or f.stat().st_size > 2_000_000:
                    continue
                try:
                    text = f.read_text(errors="ignore")
                except OSError:
                    continue
                for layer, found in marker_hits(text, layers).items():
                    hits.setdefault(layer, set()).update(found)
                    files_with_hits.setdefault(layer, set()).add(str(f.relative_to(skill)))
                scrub.update(m.group(0) for m in SCRUB.finditer(text))
            layer = next((l for l in order if l in hits), "core")
            rows.append({
                "skill": skill.name, "suggested_layer": layer,
                "hits": "; ".join(f"{k}: {', '.join(sorted(v)[:5])}" for k, v in hits.items()),
                "files": "; ".join(f"{k}: {', '.join(sorted(v)[:4])}" for k, v in files_with_hits.items()),
                "scrub": ", ".join(sorted(scrub)[:3]), "path": str(skill),
            })

    w = sys.stdout.write
    w("| Skill | Suggested layer | Marker hits | Needs scrub |\n|---|---|---|---|\n")
    for r in sorted(rows, key=lambda r: (r["suggested_layer"], r["skill"])):
        w(f"| {r['skill']} | {r['suggested_layer']} | {r['hits'] or '-'} | {r['scrub'] or '-'} |\n")
    if args.csv:
        with open(args.csv, "w", newline="") as fh:
            cw = csv.DictWriter(fh, fieldnames=list(rows[0].keys()) if rows else ["skill"])
            cw.writeheader()
            cw.writerows(rows)
    counts = {}
    for r in rows:
        counts[r["suggested_layer"]] = counts.get(r["suggested_layer"], 0) + 1
    w(f"\n{len(rows)} skills: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items())) + "\n")


if __name__ == "__main__":
    main()
