#!/usr/bin/env python3
r"""Load reviewed ADR Markdown files into Qdrant under one namespace.

    # core ADRs (this repo)
    python3 scripts/brain/seed_adrs.py docs/adr --namespace core:adr

    # an overlay's ADRs and its relationship map
    python3 scripts/brain/seed_adrs.py ../myorg-agent-overlay/adr --namespace myorg:adr
    python3 scripts/brain/seed_adrs.py ../client-agent-overlay/registry --namespace client:registry --doc-type registry

Git is the source of truth; Qdrant is rebuilt from it. Re-running is safe:
each ADR's old chunks are deleted before the new ones are written, and
--prune removes ADRs from the namespace that no longer exist on disk.

Only files with frontmatter containing a title are loaded. Folders starting
with "_" (like _inbox) and README.md / TEMPLATE.md are skipped.
"""
from __future__ import annotations

import argparse
import time
import uuid
from pathlib import Path

from common import (COLLECTION, OLLAMA_MODEL, OLLAMA_URL, QDRANT_URL, chunk_text,
                    http_json, parse_frontmatter, slugify)

NS_UUID = uuid.UUID("6f1c2a4e-9b7d-4c1e-8a35-2d0f6b9e7a10")


def embed(text: str, url: str, model: str) -> list[float]:
    return http_json("POST", f"{url}/api/embeddings", {"model": model, "prompt": text}, timeout=120)["embedding"]


def collect(dirs: list[str]) -> list[Path]:
    files = []
    for d in dirs:
        for p in sorted(Path(d).rglob("*.md")):
            if any(part.startswith("_") for part in p.relative_to(d).parts):
                continue
            if p.name.upper() in {"README.MD", "TEMPLATE.MD"}:
                continue
            files.append(p)
    return files


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--namespace", default="core:adr")
    ap.add_argument("--doc-type", default="adr", help="payload doc_type; use 'registry' for relationship maps")
    ap.add_argument("--qdrant", default=QDRANT_URL)
    ap.add_argument("--collection", default=COLLECTION)
    ap.add_argument("--ollama", default=OLLAMA_URL)
    ap.add_argument("--model", default=OLLAMA_MODEL)
    ap.add_argument("--prune", action="store_true", help="delete ADRs in the namespace that are no longer on disk")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    plan = []
    for f in collect(args.dirs):
        meta, body = parse_frontmatter(f.read_text())
        if not meta.get("title"):
            print(f"  skip (no frontmatter title): {f}")
            continue
        adr_id = meta.get("id") or slugify(meta["title"])
        doc_key = f"{args.namespace}:{adr_id}"
        header = f"{meta.get('id', '')} {meta['title']} (status: {meta.get('status', 'unknown')})".strip()
        plan.append((f, meta, body.strip(), adr_id, doc_key, header))

    print(f"{len(plan)} ADRs -> namespace {args.namespace}")
    for f, meta, body, adr_id, _, _ in plan:
        print(f"  {adr_id:12s} {meta.get('status', '?'):12s} {len(chunk_text(body)):2d} chunks  {f}")
    if args.dry_run or not plan:
        return

    base = f"{args.qdrant}/collections/{args.collection}"
    info = http_json("GET", base)["result"]
    vec_cfg = info["config"]["params"]["vectors"]
    dims = vec_cfg.get("size") if isinstance(vec_cfg, dict) else None
    probe = embed("dimension probe", args.ollama, args.model)
    if dims and len(probe) != dims:
        raise SystemExit(f"Embedding size {len(probe)} from {args.model} does not match collection size {dims}. "
                         "Point --collection/--model at a matching pair.")

    now = int(time.time() * 1000)
    keys = []
    for f, meta, body, adr_id, doc_key, header in plan:
        keys.append(doc_key)
        chunks = chunk_text(body)
        http_json("POST", f"{base}/points/delete?wait=true",
                  {"filter": {"must": [{"key": "doc_key", "match": {"value": doc_key}}]}})
        tags = sorted(set(meta.get("tags") or []) | {args.doc_type})
        points = []
        for i, c in enumerate(chunks):
            points.append({
                "id": str(uuid.uuid5(NS_UUID, f"{doc_key}#{i}")),
                "vector": embed(f"{header}\n{c}", args.ollama, args.model),
                "payload": {
                    "project": args.namespace, "timestamp": now, "source": "seed_adrs",
                    "tags": tags, "chunk_index": i, "chunk_count": len(chunks),
                    "doc_id": str(uuid.uuid5(NS_UUID, doc_key)), "doc_key": doc_key,
                    "doc_type": args.doc_type, "scope": meta.get("scope", ""), "adr_id": adr_id,
                    "status": meta.get("status", ""), "title": meta["title"],
                    "source_path": str(f.name), "content": c,
                },
            })
        http_json("PUT", f"{base}/points?wait=true", {"points": points})
        print(f"  seeded {adr_id} ({len(points)} chunks)")

    if args.prune:
        http_json("POST", f"{base}/points/delete?wait=true", {"filter": {
            "must": [{"key": "project", "match": {"value": args.namespace}},
                     {"key": "doc_type", "match": {"value": args.doc_type}}],
            "must_not": [{"key": "doc_key", "match": {"any": keys}}]}})
        print(f"  pruned {args.doc_type} docs no longer on disk")
    print("done")


if __name__ == "__main__":
    main()
