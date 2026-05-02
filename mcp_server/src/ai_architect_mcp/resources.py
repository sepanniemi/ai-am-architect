"""arch://<repo>/<path> URI resolver.

In Phase 1 v0 (laptop mode), repos are resolved from local checkouts via
$AIA_LOCAL_REPOS (semicolon- or comma-separated `id=path` pairs). Plan D
adds SCM-backed resolution; this module's parse_uri / list / read API
stays stable.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


class ResourceNotFound(Exception):  # noqa: N818
    """Raised when a URI does not resolve to a tracked markdown file."""


@dataclass(frozen=True)
class Resource:
    repo_id: str
    path: str
    markdown: str


@dataclass(frozen=True)
class ResourceListing:
    repo_id: str
    path: str
    size_bytes: int


def parse_uri(uri: str) -> tuple[str, str]:
    parsed = urlparse(uri)
    if parsed.scheme != "arch":
        raise ValueError(f"unsupported scheme: {parsed.scheme!r}")
    repo = parsed.netloc
    path = parsed.path.lstrip("/")
    if not repo or not path:
        raise ValueError(f"malformed arch:// URI: {uri!r}")
    return repo, path


def _local_repos() -> dict[str, Path]:
    raw = os.environ.get("AIA_LOCAL_REPOS", "")
    out: dict[str, Path] = {}
    for tok in [t for t in raw.replace(",", ";").split(";") if t.strip()]:
        if "=" not in tok:
            continue
        rid, path = tok.split("=", 1)
        out[rid.strip()] = Path(path.strip()).expanduser().resolve()
    return out


def _repo_root(repo_id: str) -> Path:
    repos = _local_repos()
    if repo_id not in repos:
        raise ResourceNotFound(f"unknown repo: {repo_id!r}")
    return repos[repo_id]


def list_resources(repo_id: str) -> list[ResourceListing]:
    root = _repo_root(repo_id)
    out: list[ResourceListing] = []
    for p in sorted(root.rglob("*.md")):
        rel = p.relative_to(root).as_posix()
        out.append(ResourceListing(repo_id=repo_id, path=rel, size_bytes=p.stat().st_size))
    return out


def read_resource(uri: str) -> Resource:
    repo, path = parse_uri(uri)
    root = _repo_root(repo)
    target = (root / path).resolve()
    # Refuse path traversal.
    if not str(target).startswith(str(root)):
        raise ResourceNotFound(f"path escapes repo: {uri!r}")
    if not target.exists() or target.suffix != ".md":
        raise ResourceNotFound(f"no markdown at: {uri!r}")
    return Resource(repo_id=repo, path=path, markdown=target.read_text(encoding="utf-8"))
