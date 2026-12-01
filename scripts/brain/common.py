r"""Shared helpers for the brain scripts. Python 3.9+ stdlib only."""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from pathlib import Path

QDRANT_URL = os.environ.get("QDRANT_URL", "http://127.0.0.1:6333")
COLLECTION = os.environ.get("QDRANT_COLLECTION", "agent-memory")
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "nomic-embed-text:latest")

# Same values the MCP server uses in mcp-server/src/chunking.ts
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200


def http_json(method: str, url: str, body: dict | None = None, timeout: int = 60) -> dict:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {url} -> HTTP {e.code}: {e.read().decode()[:500]}")
    except urllib.error.URLError as e:
        raise SystemExit(f"{method} {url} -> {e.reason}. Is the service running?")


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Port of chunkText() in mcp-server/src/chunking.ts."""
    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        nxt = max(end - overlap, 0)
        if end == len(text):
            break
        start = nxt if nxt > start else end
    return chunks


def merge_chunks(parts: list[str], overlap: int = CHUNK_OVERLAP) -> str:
    """Reassemble chunks written by chunk_text(). Each chunk repeats the last
    `overlap` characters of the previous one, so check that exact overlap
    first; search for a shorter one only if it is missing, and fall back to
    a newline join when nothing lines up."""
    if not parts:
        return ""
    out = parts[0]
    prev = parts[0]
    for nxt in parts[1:]:
        if len(prev) >= overlap and prev[-overlap:] == nxt[:overlap]:
            out += nxt[overlap:]
        else:
            for k in range(min(len(prev), len(nxt), overlap) - 1, 20, -1):
                if prev.endswith(nxt[:k]):
                    out += nxt[k:]
                    break
            else:
                out += "\n" + nxt
        prev = nxt
    return out


def fix_timestamp(ts) -> int:
    """The old migration script stored seconds in a millisecond field."""
    ts = int(ts or 0)
    return ts * 1000 if 0 < ts < 10**12 else ts


def markers_file(p: str) -> Path:
    path = Path(p)
    return path / "markers.txt" if path.is_dir() else path


def layer_name(p: str) -> str:
    """Overlay folder name, e.g. ../client-agent-overlay -> client-agent-overlay."""
    path = markers_file(p)
    return path.parent.resolve().name if path.name == "markers.txt" else path.stem


def load_markers(paths: list[str]) -> tuple[dict[str, list[re.Pattern]], dict[str, list[str]]]:
    """Each markers file holds one regex per line; '#' starts a comment.
    Lines starting with `ns:` are namespace prefixes owned by that layer.
    Returns (content patterns by layer, namespace prefixes by layer)."""
    layers: dict[str, list[re.Pattern]] = {}
    prefixes: dict[str, list[str]] = {}
    for p in paths:
        name = layer_name(p)
        pats, ns = [], []
        for line in markers_file(p).read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("ns:"):
                ns.append(line[3:])
            else:
                pats.append(re.compile(line, re.I))
        layers[name], prefixes[name] = pats, ns
    return layers, prefixes


def marker_hits(text: str, layers: dict[str, list[re.Pattern]]) -> dict[str, list[str]]:
    hits: dict[str, list[str]] = {}
    for layer, pats in layers.items():
        found = sorted({m.group(0) for p in pats for m in p.finditer(text)})
        if found:
            hits[layer] = found[:10]
    return hits


FRONTMATTER = re.compile(r"^---\n(.*?)\n---\n?", re.S)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Minimal YAML subset: `key: value` and `key: [a, b]`."""
    m = FRONTMATTER.match(text)
    if not m:
        return {}, text
    meta: dict = {}
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k.strip()] = [x.strip().strip("'\"") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k.strip()] = v.strip("'\"")
    return meta, text[m.end():]


def slugify(s: str, maxlen: int = 60) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:maxlen].rstrip("-") or "untitled"
