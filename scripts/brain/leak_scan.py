#!/usr/bin/env python3
r"""Fail if a repo contains content from a layer it must not hold.

    # before pushing core: nothing from any overlay
    python3 scripts/brain/leak_scan.py . --deny ../client-agent-overlay --deny ../myorg-agent-overlay

    # in CI, where overlays are not checked out: patterns come from a secret
    LEAK_MARKERS="$(printf 'acme-client\\n123456789012\\n')" python3 scripts/brain/leak_scan.py .

Always checks for hardcoded home paths and token-shaped strings.
Exit code 1 when anything is found.
"""
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
from pathlib import Path

from common import load_markers, marker_hits

ALWAYS = [
    re.compile(r"/Users/(?!__|\$|<|you\b|me\b|user\b|username\b|example\b)[A-Za-z0-9._-]+/"),
    re.compile(r"\bAKIA(?![0-9A-Z]*EXAMPLE)[0-9A-Z]{16}\b"),
    re.compile(r"\b(sk|rk)-[A-Za-z0-9_-]{24,}"),
    re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]
SKIP_DIRS = {".git", "node_modules", "dist", "brain-export", "qdrant_data", "ollama_data", ".gitnexus", "__pycache__"}
SKIP_FILES = {"markers.txt", "package-lock.json", "leak_scan.py", "triage.py", "classify_skills.py"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("root")
    ap.add_argument("--deny", action="append", default=[], help="overlay folder or markers file whose content must not appear")
    args = ap.parse_args()

    sources = list(args.deny)
    env = os.environ.get("LEAK_MARKERS", "").strip()
    if env:
        tmp = Path(tempfile.mkdtemp()) / "env-markers.txt"
        tmp.write_text(env + "\n")
        sources.append(str(tmp))
    layers, _ = load_markers(sources) if sources else ({}, {})

    findings = 0
    for f in Path(args.root).rglob("*"):
        if not f.is_file() or any(p in SKIP_DIRS for p in f.parts) or f.name in SKIP_FILES:
            continue
        if f.stat().st_size > 2_000_000:
            continue
        try:
            text = f.read_text(errors="strict")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, line in enumerate(text.splitlines(), 1):
            hit = [m.group(0) for p in ALWAYS for m in p.finditer(line)]
            for layer, found in marker_hits(line, layers).items():
                hit += [f"{layer}:{x}" for x in found]
            if hit:
                findings += 1
                print(f"{f}:{lineno}: {', '.join(sorted(set(hit))[:5])}")
    if findings:
        print(f"\n{findings} line(s) need attention", file=sys.stderr)
        sys.exit(1)
    print("clean")


if __name__ == "__main__":
    main()
