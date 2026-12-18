"""Hand a spoken or typed request to Forge, the coding agent in Forge Studio.

    "di' a Forge di sistemare il bug del login in robocop"
    "tell Forge to add a dark mode to the dashboard"
    "dile a Forge que revise los tests"

The Forge extension writes ~/.forge/bridge.json ({"port", "token"}) while an
editor window is open and listens on 127.0.0.1 only. Freefall posts the
request there; Forge starts a chat in the named project (or the open one),
waits for the answer and sends back a short summary, which Freefall says.
No screen is captured and nothing is clicked for this.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

MAX_TEXT = 4000
TIMEOUT_S = 900
SAY_CHARS = 400


@dataclass
class ForgeRequest:
    text: str
    project: str | None = None


_LEADS = [
    # Italian
    re.compile(
        r"^(?:di['’]?|dì|dici|chiedi|scrivi|manda|passa)\s+a\s+forge\s+(?:di\s+|che\s+|per\s+)?(?P<rest>.+)$", re.I
    ),
    # English
    re.compile(r"^(?:tell|ask)\s+forge\s+(?:to\s+)?(?P<rest>.+)$", re.I),
    # Spanish
    re.compile(r"^(?:dile|p[ií]dele|pregunta(?:le)?)\s+a\s+forge\s+(?:que\s+|de\s+)?(?P<rest>.+)$", re.I),
    # "Forge, fix the tests" / "Forge: ..."
    re.compile(r"^forge\s*[,:]\s*(?P<rest>.+)$", re.I),
]
_POLITE = re.compile(r"^(?:please\s+|per\s+favore[,\s]+|hey\s+freefall[,\s]+|freefall[,\s]+)+", re.I)
_PROJECT = re.compile(
    r"\s+(?:nel\s+progetto|in\s+the\s+project|in\s+progetto|in\s+the|en\s+el\s+proyecto|in|en|on)\s+"
    r"(?P<name>[\w][\w .-]{0,59})$",
    re.I,
)


def match(text: str) -> ForgeRequest | None:
    """The request for Forge in `text`, or None when it is not addressed to Forge."""
    if not isinstance(text, str):
        return None
    s = _POLITE.sub("", text.strip()).rstrip(" .!")
    for lead in _LEADS:
        if m := lead.match(s):
            rest = m["rest"].strip()
            if not rest:
                return None
            project = None
            if p := _PROJECT.search(rest):
                project = p["name"].strip()
            return ForgeRequest(text=rest[:MAX_TEXT], project=project)
    return None


def endpoint_path() -> Path:
    return Path.home() / ".forge" / "bridge.json"


def read_endpoint(path: Path | None = None) -> tuple[int, str] | None:
    try:
        data = json.loads((path or endpoint_path()).read_text(encoding="utf-8"))
        port, token = int(data["port"]), data["token"]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not isinstance(token, str) or len(token) < 32 or not 0 < port < 65536:
        return None
    return port, token


class ForgeUnavailable(RuntimeError):
    pass


def send(req: ForgeRequest, *, path: Path | None = None, timeout: float = TIMEOUT_S) -> dict:
    """POST the request to Forge and wait for its reply. Blocking: run it in a thread."""
    endpoint = read_endpoint(path)
    if endpoint is None:
        raise ForgeUnavailable("Forge non è aperto: apri Forge Studio e riprova.")
    port, token = endpoint
    body = json.dumps({"text": req.text, "project": req.project, "wait": True, "timeout_s": int(timeout)}).encode()
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}/prompt",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout + 30) as response:
            return json.loads(response.read(1 << 20) or b"{}")
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read(1 << 16) or b"{}").get("error")
        except ValueError:
            detail = None
        raise ForgeUnavailable(detail or f"Forge ha risposto con un errore ({exc.code}).") from exc
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise ForgeUnavailable("Forge non risponde: è aperto Forge Studio?") from exc


def summary(reply: dict) -> str:
    """A short line to say back: Forge's own summary, else the start of its answer."""
    text = reply.get("summary") or reply.get("reply") or ""
    if not isinstance(text, str) or not text.strip():
        return "Forge ha ricevuto la richiesta."
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"\s+", " ", text).strip()
    return text if len(text) <= SAY_CHARS else text[: SAY_CHARS - 1].rsplit(" ", 1)[0] + "…"
