# mcp_server/src/ai_architect_mcp/_secrets.py
"""Resolve secret references at process start.

Plan I supports two reference forms:
  - env:VAR_NAME              — read from environment
  - vault://kv/ai-architect/x — translated by ESO into env vars at pod
                                creation; this resolver therefore looks
                                up a synthesized env var name derived
                                from the path's last segment in CAPS.
"""

from __future__ import annotations

import os


def resolve(ref: str | None) -> str | None:
    if not ref:
        return None
    if ref.startswith("env:"):
        return os.environ.get(ref.removeprefix("env:"))
    if ref.startswith("vault://"):
        # Convention: ESO writes /kv/ai-architect/<name> as env <NAME-UPPER>.
        last = ref.rsplit("/", 1)[-1].upper().replace("-", "_")
        return os.environ.get(last)
    raise ValueError(f"unknown secret reference scheme: {ref}")
