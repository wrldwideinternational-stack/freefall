"""Opening something is not idempotent: a review saw YouTube opened four times
because each copy changed the screen, so the repeat guard never fired."""

import asyncio

from freefall.brain.navigate import NavGuard, nav_key
from freefall.commands import Command
from test_brain import _live, _screen_moves_after_each_action

OPEN = 'open "https://www.youtube.com"\n'


def _ran(brain, line):
    return [c for c in brain.confirmed if c.startswith(line.strip()) and "skipped" not in c]


def _skipped(brain):
    return [c for c in brain.confirmed if "skipped: the same" in c]


def test_opening_the_same_site_again_soon_is_refused_once():
    brain, provider, _, _ = _live([OPEN, OPEN, 'done "opened"\n'], max_turns=3)
    _screen_moves_after_each_action(brain)
    asyncio.run(brain.run("open youtube"))
    assert len(_skipped(brain)) == 1
    assert "already did 'open https://www.youtube.com'" in provider.calls[2]["messages"][1].content


def test_writing_it_again_after_the_refusal_opens_another_copy():
    brain, _, _, _ = _live([OPEN, OPEN, OPEN, 'done "opened"\n'], max_turns=4)
    _screen_moves_after_each_action(brain)
    asyncio.run(brain.run("open youtube twice"))
    assert len(_skipped(brain)) == 1


def test_nav_key_names_what_opens():
    def press(*keys):
        return Command("press", {"keys": list(keys)}, "press " + "+".join(keys))

    assert nav_key(Command("open", {"text": "Safari"}, 'open "Safari"')) == "open safari"
    assert nav_key(press("cmd", "t")) == "new tab"
    assert nav_key(press("ctrl", "t")) == "new tab"
    assert nav_key(press("return"), typed="youtube.com") == "go to youtube.com"
    assert nav_key(press("return"), typed="hello world") is None
    assert nav_key(Command("click", {"x": 1, "y": 1}, "click 1 1")) is None


def test_nav_guard_window():
    guard = NavGuard(window_s=10)
    guard.record("new tab", 0.0)
    assert guard.check("new tab", 3.0) == 3.0  # refused
    assert guard.check("new tab", 4.0) is None  # insisted: allowed
    guard.record("new tab", 4.0)
    assert guard.check("new tab", 20.0) is None  # outside the window


def test_after_opening_the_next_turn_waits_until_the_screen_is_still():
    brain, _, _, _ = _live([OPEN, 'done "opened"\n'], max_turns=2)
    frames = []
    loading = [3]  # the page keeps redrawing for three more frames

    async def wait_change_after(t, timeout, client_t=None):
        frame = brain.ring.newest()
        if loading[0] <= 0:
            return None
        loading[0] -= 1
        frames.append(frame)
        return frame

    brain.ring.wait_change_after = wait_change_after
    asyncio.run(brain.run("open youtube"))
    assert loading[0] == 0  # it waited through every loading frame before planning again
