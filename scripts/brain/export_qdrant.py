#!/usr/bin/env python3
r"""Dump every point's payload from the Qdrant collection to JSONL (no vectors).

Run on the machine where Qdrant is listening:

    python3 scripts/brain/export_qdrant.py --out brain-export/points.jsonl

Vectors are left out on purpose. They depend on the embedding model
(768-dim Ollama locally, 1024-dim Bedrock in prod), so anything reused in
another project is re-embedded from text by seed_adrs.py.
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

from common import COLLECTION, QDRANT_URL, http_json


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default=QDRANT_URL)
    ap.add_argument("--collection", default=COLLECTION)
    ap.add_argument("--out", default="brain-export/points.jsonl")
    ap.add_argument("--page", type=int, default=256)
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    info = http_json("GET", f"{args.url}/collections/{args.collection}")
    total = info.get("result", {}).get("points_count")
    print(f"collection {args.collection}: {total} points")

    per_project: collections.Counter = collections.Counter()
    offset = None
    n = 0
    with out.open("w") as fh:
        while True:
            body = {"limit": args.page, "with_payload": True, "with_vector": False}
            if offset is not None:
                body["offset"] = offset
            res = http_json("POST", f"{args.url}/collections/{args.collection}/points/scroll", body)["result"]
            for pt in res.get("points", []):
                fh.write(json.dumps({"id": pt["id"], "payload": pt.get("payload", {})}) + "\n")
                per_project[pt.get("payload", {}).get("project", "<none>")] += 1
                n += 1
            offset = res.get("next_page_offset")
            if offset is None:
                break

    print(f"wrote {n} points to {out}")
    print("\nchunks per namespace:")
    for proj, c in per_project.most_common():
        print(f"  {c:6d}  {proj}")


if __name__ == "__main__":
    main()
