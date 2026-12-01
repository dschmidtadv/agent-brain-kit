#!/usr/bin/env python3
r"""Turn triaged ADR documents into Markdown files with frontmatter.

    python3 scripts/brain/extract_adrs.py brain-export/triage/documents.jsonl \
        --scope core --out docs/adr/_inbox

Files land in an inbox folder for review. Move each one into docs/adr/ (or an
overlay's adr/ folder) once you have read it. seed_adrs.py ignores folders
whose name starts with an underscore, so nothing in the inbox reaches Qdrant.

Scopes are the names triage.py printed: `core` or an overlay folder name
such as `client-agent-overlay`. Use --project and --all to pull other
documents, for example the relationship map:

    python3 scripts/brain/extract_adrs.py brain-export/triage/documents.jsonl \
        --scope client-agent-overlay --project shared:registry --all \
        --out ../client-agent-overlay/registry/_inbox

Duplicates (the same title stored more than once) keep the newest copy; the
others are listed in <out>/_duplicates.txt.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path

from common import fix_timestamp, slugify

ADR_NUM = re.compile(r"\bADR[-\s]?(\d{1,3})(?![\d-])", re.I)
ORIG_ID = re.compile(r"\bADR[-\s]?[A-Z0-9][A-Z0-9-]*\d", re.I)
STATUS = re.compile(r"\*{0,2}Status:?\*{0,2}:?\s*\**\s*([A-Za-z][A-Za-z ()-]{1,40})", re.I)


def clean_title(t: str) -> str:
    t = re.sub(r"^ADR[-\s]?[A-Z0-9-]*\d\s*[:.-]\s*", "", t, flags=re.I)
    return re.sub(r"^ADR\s*[:.-]\s*", "", t, flags=re.I).strip() or t


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("documents")
    ap.add_argument("--scope", action="append", default=[], help="scope(s) to extract; default core")
    ap.add_argument("--out", default="docs/adr/_inbox")
    ap.add_argument("--project", action="append", default=[], help="only namespaces starting with this prefix")
    ap.add_argument("--all", action="store_true", help="include non-ADR documents (registry maps, manifests)")
    args = ap.parse_args()
    scopes = set(args.scope or ["core"])

    docs = [json.loads(l) for l in Path(args.documents).read_text().splitlines() if l.strip()]
    adrs = [d for d in docs if (args.all or d["is_adr"]) and d["scope"] in scopes
            and (not args.project or any(d["project"].startswith(p) for p in args.project))]

    newest: dict[str, dict] = {}
    dupes: list[str] = []
    for d in sorted(adrs, key=lambda d: fix_timestamp(d["timestamp"])):
        key = re.sub(r"\W+", " ", clean_title(d["title"]).lower()).strip()
        if key in newest:
            dupes.append(f"{newest[key]['title']}  ({newest[key]['project']}, superseded by a newer copy)")
        newest[key] = d

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for d in newest.values():
        m = ADR_NUM.search(d["title"]) or ADR_NUM.search(d["content"][:300])
        num = int(m.group(1)) if m else None
        sm = STATUS.search(d["content"][:1200])
        status = sm.group(1).strip().split()[0].lower() if sm else "unknown"
        ts = fix_timestamp(d["timestamp"])
        date = dt.datetime.fromtimestamp(ts / 1000).date().isoformat() if ts else ""
        title = clean_title(d["title"])
        tags = sorted(set(d["tags"]) | {"adr"})
        fm = [
            "---",
            f"id: {'ADR-%03d' % num if num is not None else ''}",
            f"title: \"{title.replace(chr(34), chr(39))}\"",
            f"status: {status}",
            f"date: {date}",
            f"scope: {d['scope']}",
            f"source_namespace: {d['project']}",
            f"original_id: {(ORIG_ID.search(d['title']) or ORIG_ID.search(d['content'][:300]) or [''])[0]}",
            f"tags: [{', '.join(tags)}]",
            f"review_flags: [{', '.join(d['flags'])}]",
            "---",
            "",
        ]
        name = f"{num:04d}-{slugify(title)}.md" if num is not None else f"x-{slugify(title)}.md"
        target = out / name
        i = 2
        while target.exists():
            target = out / name.replace(".md", f"-{i}.md")
            i += 1
        target.write_text("\n".join(fm) + d["content"].rstrip() + "\n")
        print(f"  {target}")
    if dupes:
        (out / "_duplicates.txt").write_text("\n".join(dupes) + "\n")
    print(f"{len(newest)} ADRs written to {out} ({len(dupes)} older duplicates skipped)")


if __name__ == "__main__":
    main()
