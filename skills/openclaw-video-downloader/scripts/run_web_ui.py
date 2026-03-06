#!/usr/bin/env python
"""Run project web_ui.py from skill context."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def resolve_project_root() -> Path:
    env_root = os.environ.get("VIDEO_DOWNLOADER_ROOT")
    if env_root:
        candidate = Path(env_root).expanduser().resolve()
        if (candidate / "web_ui.py").exists():
            return candidate

    here = Path(__file__).resolve()
    candidates = [
        here.parents[3],  # repo root when skill lives in ./skills/openclaw-video-downloader
        Path.cwd().resolve(),
    ]
    for c in candidates:
        if (c / "web_ui.py").exists():
            return c

    raise FileNotFoundError("Cannot locate web_ui.py. Set VIDEO_DOWNLOADER_ROOT to project root.")


def main() -> int:
    root = resolve_project_root()
    script = root / "web_ui.py"
    cmd = [sys.executable, str(script), *sys.argv[1:]]
    return subprocess.call(cmd, cwd=str(root))


if __name__ == "__main__":
    raise SystemExit(main())
