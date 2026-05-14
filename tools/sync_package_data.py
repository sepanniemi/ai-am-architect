"""Copy templates/ and schemas/ from repo root into the mcp_server package.

The MCP server resolves templates from $AIA_TOOLS_REPO at dev time and
from package-data when installed. This script keeps the in-package
copy in sync so `pipx install ai-architect-mcp` works out of the box
without requiring the user to clone the tools repo.
"""

from __future__ import annotations

import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC_TPL = REPO / "templates"
SRC_SCH = REPO / "schemas"
DST = REPO / "mcp_server" / "src" / "ai_architect_mcp"


def sync(tag: str, src: Path) -> None:
    dst = DST / tag
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
    print(f"copied {src} -> {dst}")


def main() -> None:
    if not SRC_TPL.exists() or not SRC_SCH.exists():
        raise SystemExit("missing templates/ or schemas/ at repo root")
    sync("templates", SRC_TPL)
    sync("schemas", SRC_SCH)


if __name__ == "__main__":
    main()
