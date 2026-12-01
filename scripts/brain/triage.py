#!/usr/bin/env python3
r"""Reassemble exported chunks into documents and sort them into layers.

    python3 scripts/brain/triage.py brain-export/points.jsonl \
        --overlay ../client-agent-overlay --overlay ../myorg-agent-overlay

Each overlay folder supplies a markers.txt: one regex per line for content
that belongs to that layer (client names, account IDs, ticket keys, hostnames),
plus `ns:<prefix>` lines for namespaces that belong to it outright. Overlays
are checked in the order given, so list the most specific (client) first.
A document with no overlay hits is classed `core`.

Writes:
  <out>/documents.jsonl   one reassembled document per line, with scope and flags
  <out>/report.md         what to review before extracting anything
"""
from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import json
import re
from pathlib import Path

from common import fix_timestamp, layer_name, load_markers, marker_hits, merge_chunks

# Always flagged, whatever the layer: things that should never ship in any repo.
SCRUB = [
    re.compile(r"/Users/[A-Za-z0-9._-]+/"),
    re.compile(r"/home/[A-Za-z0-9._-]+/"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\b(sk|rk)-[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
]

ADR_HEAD = re.compile(r"(?im)^#{1,3}\s*(ADR[-\s]?\d+|ADR\b|Architecture Decision)")
ADR_NUM = re.compile(r"\bADR[-\s]?(\d{1,4})\b", re.I)


def norm_tags(raw) -> list[str]:
    """Tags were stored as a list by the server but as a string by some scripts."""
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            val = json.loads(raw)
            if isinstance(val, list):
                return [str(t).strip() for t in val if str(t).strip()]
        except ValueError:
            pass
        return [t.strip().strip("[]\"' ") for t in raw.split(",") if t.strip().strip("[]\"' ")]
    return [str(t).strip() for t in raw if str(t).strip()]


def is_adr(text: str, tags: list[str]) -> bool:
    if any(t.lower() == "adr" for t in tags):
        return True
    head = text[:800]
    if ADR_HEAD.search(head):
        return True
    return bool(re.search(r"\*\*Status:?\*\*", head) and re.search(r"(?i)\bdecision\b", head))


def title_of(text: str) -> str:
    for line in text.splitlines():
        if line.startswith("#"):
            return line.lstrip("#").strip()[:140]
    return text.strip().splitlines()[0][:140] if text.strip() else "(empty)"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("export")
    ap.add_argument("--overlay", action="append", default=[], help="overlay folder (or a markers file); repeatable")
    ap.add_argument("--out", default="brain-export/triage")
    args = ap.parse_args()

    layers, ns_prefixes = load_markers(args.overlay)
    order = [layer_name(p) for p in args.overlay]

    groups: dict[tuple, list[dict]] = collections.defaultdict(list)
    for line in Path(args.export).read_text().splitlines():
        if not line.strip():
            continue
        pl = json.loads(line)["payload"]
        key = ("doc", pl["doc_id"]) if pl.get("doc_id") else (pl.get("project"), pl.get("source"), pl.get("timestamp"))
        groups[key].append(pl)

    docs = []
    for key, parts in groups.items():
        parts.sort(key=lambda p: p.get("chunk_index", 0))
        first = parts[0]
        text = merge_chunks([p.get("content", "") for p in parts])
        tags = sorted({t for p in parts for t in norm_tags(p.get("tags"))})
        project = first.get("project", "")
        ts = first.get("timestamp") or 0
        flags = []
        if ts and ts < 10**12:
            flags.append("timestamp_suspect")
        if not tags:
            flags.append("untagged")
        scope = "core"
        hits = marker_hits(text, layers)
        for layer in order:
            if layer in hits or any(project.startswith(pre) for pre in ns_prefixes.get(layer, [])):
                scope = layer
                break
        scrub = sorted({m.group(0) for pat in SCRUB for m in pat.finditer(text)})
        if scrub:
            flags.append("needs_scrub")
        docs.append({
            "doc_key": hashlib.sha1(json.dumps(key, default=str).encode()).hexdigest()[:12],
            "project": project, "source": first.get("source"), "timestamp": ts,
            "tags": tags, "chunks": len(parts), "title": title_of(text),
            "is_adr": is_adr(text, tags), "scope": scope, "marker_hits": hits,
            "scrub_hits": scrub[:10], "flags": flags, "content": text,
        })

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "documents.jsonl").open("w") as fh:
        for d in sorted(docs, key=lambda d: (d["scope"], d["project"], d["title"])):
            fh.write(json.dumps(d) + "\n")

    by = collections.Counter((d["scope"], d["is_adr"]) for d in docs)
    scopes = sorted({d["scope"] for d in docs})
    lines = [f"# Brain triage report", "", f"Generated {dt.datetime.now().isoformat(timespec='seconds')} from `{args.export}`", "",
             f"{len(docs)} documents reassembled from {sum(d['chunks'] for d in docs)} chunks.", "",
             "| Scope | ADRs | Other docs |", "|---|---|---|"]
    for s in scopes:
        lines.append(f"| {s} | {by[(s, True)]} | {by[(s, False)]} |")
    lines += ["", "## ADR candidates", "", "Check every `core` row: no client names, account IDs, hostnames or ticket keys. "
              "Rows marked needs_scrub contain paths, emails or token-shaped strings.", "",
              "| Scope | Title | Namespace | Date | Flags | Hits |", "|---|---|---|---|---|---|"]
    for d in sorted((d for d in docs if d["is_adr"]), key=lambda d: (d["scope"], d["title"])):
        date = dt.datetime.fromtimestamp(fix_timestamp(d["timestamp"]) / 1000).date().isoformat() if d["timestamp"] else "?"
        hits = "; ".join(f"{k}: {', '.join(v[:4])}" for k, v in d["marker_hits"].items())
        if d["scrub_hits"]:
            hits = (hits + "; " if hits else "") + "scrub: " + ", ".join(d["scrub_hits"][:3])
        lines.append(f"| {d['scope']} | {d['title'].replace('|', '/')} | `{d['project']}` | {date} | {', '.join(d['flags'])} | {hits} |")
    ns = collections.Counter(d["project"] for d in docs)
    untagged = collections.Counter(d["project"] for d in docs if "untagged" in d["flags"])
    bad_ts = collections.Counter(d["project"] for d in docs if "timestamp_suspect" in d["flags"])
    lines += ["", "## Namespaces", "", "| Namespace | Docs | Untagged | Suspect timestamp |", "|---|---|---|---|"]
    for p, c in ns.most_common():
        lines.append(f"| `{p}` | {c} | {untagged[p]} | {bad_ts[p]} |")
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(f"{len(docs)} documents -> {out/'documents.jsonl'}")
    print(f"report -> {out/'report.md'}")
    for s in scopes:
        print(f"  {s:20s} ADRs={by[(s, True)]:3d}  other={by[(s, False)]:4d}")


if __name__ == "__main__":
    main()
