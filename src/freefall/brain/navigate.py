"""Navigation lines that open something new: an app, a link, a tab, a window.

Two problems they caused (a review that opened YouTube four times in a row):

* The screen changes the moment a tab or window starts to open, but the page
  is still loading. Planning the next turn on that first changed frame shows a
  half-drawn screen, so the model opens it again. After these lines the loop
  waits until the screen is still (`settle_quiet_s`) before the next turn.
* Opening is not idempotent: each copy is another tab or window. The repeat
  guard only counts a turn as repeated when the screen did not change, which
  never holds for opening. NavGuard refuses the same opening again within
  `window_s`, and lets it through if the model writes it again right after the
  refusal (it asked for another copy on purpose).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..commands import Command

NEW_TAB = frozenset({"cmd+t", "ctrl+t", "control+t"})
NEW_WINDOW = frozenset({"cmd+n", "ctrl+n", "control+n", "cmd+shift+n", "ctrl+shift+n", "control+shift+n"})


def _chord(cmd: Command) -> str:
    keys = cmd.args.get("keys") or []
    if isinstance(keys, str):
        keys = [keys]
    mods = sorted(k.lower() for k in keys if k.lower() in {"cmd", "ctrl", "control", "shift", "alt", "option"})
    rest = [k.lower() for k in keys if k.lower() not in {"cmd", "ctrl", "control", "shift", "alt", "option"}]
    return "+".join(mods + rest)


def nav_key(cmd: Command, typed: str | None = None) -> str | None:
    """What this line opens, or None when it opens nothing new.

    `typed` is the text typed just before a Return: a Return after typing an
    address navigates to it."""
    if cmd.verb == "open":
        return "open " + str(cmd.args.get("text", "")).strip().lower().rstrip("/")
    if cmd.verb != "press":
        return None
    chord = _chord(cmd)
    if chord in NEW_TAB:
        return "new tab"
    if chord in NEW_WINDOW:
        return "new window"
    if chord == "return" and typed and ("." in typed or typed.lower().startswith(("http:", "https:"))):
        if " " not in typed.strip():
            return "go to " + typed.strip().lower().rstrip("/")
    return None


@dataclass
class NavGuard:
    window_s: float = 10.0
    _seen: dict[str, float] = field(default_factory=dict)
    _refused: str | None = None

    def check(self, key: str, now: float) -> float | None:
        """Seconds since the same opening ran, when this one should be refused."""
        at = self._seen.get(key)
        if at is None or now - at > self.window_s:
            self._refused = None
            return None
        if self._refused == key:
            # Written again right after the refusal: the model wants another copy.
            self._refused = None
            return None
        self._refused = key
        return now - at

    def record(self, key: str, now: float) -> None:
        self._seen[key] = now
