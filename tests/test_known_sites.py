"""Well-known websites named without a domain open in the browser, not as apps."""

import pytest

from freefall import instant
from freefall.open_links import known_site


@pytest.mark.parametrize(
    "text, line",
    [
        ("open youtube", 'open "https://www.youtube.com"'),
        ("open YouTube", 'open "https://www.youtube.com"'),
        ("open you tube", 'open "https://www.youtube.com"'),
        ("open gmail", 'open "https://mail.google.com"'),
        ("open the github website", 'open "https://github.com"'),
        ("open ChatGPT", 'open "https://chatgpt.com"'),
        ("open spotify web", 'open "https://open.spotify.com"'),
    ],
)
def test_known_sites_open_as_links(text, line):
    intent = instant.match(text)
    assert intent is not None
    assert instant.plan(intent, 1000, 800) == [line]


@pytest.mark.parametrize("text, line", [("open the youtube app", 'open "youtube"'), ("open spotify", 'open "spotify"')])
def test_apps_stay_apps(text, line):
    intent = instant.match(text)
    assert intent is not None
    assert instant.plan(intent, 1000, 800) == [line]


def test_known_site_ignores_unknown_names():
    assert known_site("Photoshop") is None
    assert known_site("YouTube.") == "https://www.youtube.com"
