"""Run the existing public-content builder/checker from the local helper."""
from __future__ import annotations
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent.parent.parent
BUILD_SCRIPT = ROOT / "scripts" / "content" / "build-public-content.mjs"
CHECK_SCRIPT = ROOT / "scripts" / "content" / "check-public-content.mjs"


def _clean_output(value: str) -> str:
    text = (value or "").strip().replace(str(ROOT), "<workspace>")
    return text[-2000:]


def rebuild_public_content() -> Dict[str, Any]:
    node = shutil.which("node")
    if not node:
        return {"ok": False, "error": "Node.js is required to build public content"}
    for script in (BUILD_SCRIPT, CHECK_SCRIPT):
        try:
            result = subprocess.run(
                [node, str(script)],
                cwd=ROOT,
                env=os.environ.copy(),
                capture_output=True,
                text=True,
                timeout=90,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": f"Public content command timed out: {script.name}"}
        except OSError as exc:
            return {"ok": False, "error": f"Cannot run {script.name}: {exc}"}
        if result.returncode != 0:
            detail = _clean_output(result.stderr) or _clean_output(result.stdout) or f"exit {result.returncode}"
            return {"ok": False, "error": detail}
    return {"ok": True}
