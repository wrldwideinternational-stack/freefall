import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from freefall import forge_bridge
from freefall.instant import match as instant_match


@pytest.mark.parametrize(
    "text,expected,project",
    [
        ("di' a Forge di sistemare il bug del login in robocop", "sistemare il bug del login in robocop", "robocop"),
        ("chiedi a Forge che test mancano", "test mancano", None),
        ("Tell Forge to add a dark mode", "add a dark mode", None),
        (
            "ask forge to fix the tests in the project VELLUTO AI",
            "fix the tests in the project VELLUTO AI",
            "VELLUTO AI",
        ),
        ("dile a Forge que revise los tests", "revise los tests", None),
        ("Forge, aggiorna il README", "aggiorna il README", None),
        ("per favore di' a forge di fare il deploy.", "fare il deploy", None),
    ],
)
def test_match(text, expected, project):
    req = forge_bridge.match(text)
    assert req is not None
    assert req.text == expected
    assert req.project == project


@pytest.mark.parametrize("text", ["apri YouTube", "open forge", "forge", "tell me a joke", ""])
def test_not_for_forge(text):
    assert forge_bridge.match(text) is None


def test_summary_strips_code_and_trims():
    long = "Fatto. " + "```py\nprint(1)\n```" + " parola" * 200
    out = forge_bridge.summary({"reply": long})
    assert "print" not in out and len(out) <= forge_bridge.SAY_CHARS
    assert forge_bridge.summary({"summary": "Ok"}) == "Ok"
    assert forge_bridge.summary({}) == "Forge ha ricevuto la richiesta."


def test_send_without_forge(tmp_path):
    with pytest.raises(forge_bridge.ForgeUnavailable):
        forge_bridge.send(forge_bridge.ForgeRequest("x"), path=tmp_path / "missing.json")


def test_send_posts_with_token(tmp_path):
    seen = {}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["auth"] = self.headers.get("Authorization")
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            out = json.dumps({"ok": True, "reply": "Sistemato."}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.handle_request, daemon=True).start()
    token = "t" * 40
    path = tmp_path / "bridge.json"
    path.write_text(json.dumps({"port": server.server_address[1], "token": token}))
    reply = forge_bridge.send(forge_bridge.ForgeRequest("fix it", "robocop"), path=path, timeout=10)
    server.server_close()
    assert reply["reply"] == "Sistemato."
    assert seen["auth"] == "Bearer " + token
    assert seen["body"]["text"] == "fix it" and seen["body"]["project"] == "robocop"


@pytest.mark.parametrize(
    "text,kind,target",
    [
        ("apri YouTube", "open", "https://www.youtube.com"),
        ("apri Safari", "open", "Safari"),
        ("apri la cartella Download", "open", "Download"),
        ("abre Safari", "open", "Safari"),
        ("per favore apri gmail", "open", "https://mail.google.com"),
    ],
)
def test_italian_spanish_open(text, kind, target):
    intent = instant_match(text, platform="windows", app="chrome")
    assert intent is not None and intent.kind == kind and intent.text == target


@pytest.mark.parametrize("text", ["apri il terminale e scrivi ciao", "abre Spotify y pon musica"])
def test_italian_spanish_tasks_go_to_model(text):
    assert instant_match(text, platform="windows", app="chrome") is None


def test_spanish_shortcut_still_wins():
    intent = instant_match("abre una nueva pestana", platform="windows", app="chrome")
    assert intent is not None and intent.kind == "press"
