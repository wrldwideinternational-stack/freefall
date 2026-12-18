"""`freefall debug export`: one zip to send when something goes wrong.

It holds the latest run log, the config files and version information, with
API keys, tokens and passwords redacted, plus a short timeline anyone can
read: what each turn did, what was skipped and why the run stopped. Typed
text is never written to the timeline.
"""

from __future__ import annotations

import json
import platform
import sys
import time
import zipfile
from pathlib import Path

from . import __version__
from .config import CONFIG_PATHS
from .redact import redact

# Event fields worth a line in the timeline. Never "text": it can be typed input.
_FIELDS = ("line", "key", "ago", "status", "reason", "error", "ok", "said", "summary", "turn")


def latest_run(runs: Path) -> Path | None:
    if runs.is_file():
        return runs
    if not runs.is_dir():
        return None
    files = [p for p in runs.glob("*.jsonl") if p.is_file()]
    return max(files, key=lambda p: (p.stat().st_mtime_ns, p.name), default=None)


def timeline(lines: list[str]) -> str:
    out = []
    for raw in lines:
        try:
            ev = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        kind = str(ev.get("type", "?"))
        parts = [f"{k}={ev[k]}" for k in _FIELDS if k in ev and ev[k] not in (None, "")]
        if "line" in ev and str(ev.get("line", "")).startswith(("type ", "el_type ")):
            parts = [p for p in parts if not p.startswith("line=")] + ["line=type [redacted]"]
        out.append(f"[{ev.get('t', '?'):>8}] {kind:<22} {' '.join(parts)}"[:400])
    return "\n".join(out) + "\n"


def default_out() -> Path:
    downloads = Path.home() / "Downloads"
    return downloads if downloads.is_dir() else Path.cwd()


def export(runs: Path, out: Path | None = None) -> Path:
    out = out or default_out()
    out.mkdir(parents=True, exist_ok=True)
    dest = out / f"freefall-debug-{time.strftime('%Y%m%d-%H%M%S')}.zip"
    run = latest_run(runs)
    info = [
        f"freefall {__version__}",
        f"python {sys.version.split()[0]}",
        f"os {platform.system()} {platform.release()} {platform.machine()}",
        f"run {run.name if run else 'none found in ' + str(runs)}",
    ]
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("version.txt", "\n".join(info) + "\n")
        if run is not None:
            lines = [redact(line) for line in run.read_text(encoding="utf-8", errors="replace").splitlines()]
            zf.writestr(f"run/{run.name}", "\n".join(lines) + "\n")
            zf.writestr("timeline.txt", timeline(lines))
        for i, cfg in enumerate(p for p in CONFIG_PATHS if p.is_file()):
            zf.writestr(f"config/{i}-{cfg.name}", redact(cfg.read_text(encoding="utf-8", errors="replace")))
    return dest
