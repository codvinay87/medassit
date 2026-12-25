#!/usr/bin/env python3
"""Remove credential references from exported n8n workflow JSON."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def strip_node_credentials(node: dict[str, Any]) -> None:
    if "credentials" in node:
        node["credentials"] = {}
    params = node.get("parameters")
    if isinstance(params, dict):
        for key in list(params.keys()):
            if "credential" in key.lower() or key in ("authentication", "headerAuth"):
                params.pop(key, None)


def strip_workflow(data: dict[str, Any]) -> dict[str, Any]:
    nodes = data.get("nodes", [])
    if isinstance(nodes, list):
        for node in nodes:
            if isinstance(node, dict):
                strip_node_credentials(node)
    return data


def main(argv: list[str] | None = None) -> int:
    argv = argv or sys.argv[1:]
    if not argv:
        print("usage: strip_credentials.py <workflow.json> [more.json ...]", file=sys.stderr)
        return 1
    for path_str in argv:
        path = Path(path_str)
        raw = json.loads(path.read_text())
        cleaned = strip_workflow(raw)
        path.write_text(json.dumps(cleaned, indent=2) + "\n")
        print(f"stripped credentials in {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())