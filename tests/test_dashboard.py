"""The dashboard's own server. The real demos are tested in test_demo and test_attacks."""

import json

import pytest
from fastapi.testclient import TestClient

import dashboard.app
import demos.stage
from dashboard.app import create_app, make_small
from dashboard.show import COMMANDS, Show
from demos.stage import Stage
from network.identity import Keys

TOKEN = {"X-Page-Token": "secret"}


class FakeShow:
    """Remembers what was started, without starting any program."""

    def __init__(self):
        self.name = None
        self.number = 0
        self.lines = []

    def start(self, name):
        self.name = name

    def is_running(self):
        return False

    def read_state(self):
        return None


@pytest.fixture
def show():
    return FakeShow()


@pytest.fixture
def client(show):
    return TestClient(create_app(show, "secret"), base_url="http://localhost")


def test_page_and_its_files_open(client):
    assert "secret" in client.get("/").text
    assert client.get("/page.js").status_code == 200
    assert client.get("/style.css").status_code == 200


def test_every_button_on_the_page_has_a_command(client):
    page = client.get("/").text
    for name in COMMANDS:
        assert f'data-run="{name}"' in page
    assert page.count("data-run=") == len(COMMANDS)


def test_every_button_says_what_it_does(client):
    """The first screen and the title of each run both show these words."""
    page = client.get("/").text
    for part in page.split("data-run=")[1:]:
        button = part.split("</button>")[0]
        assert "<b>" in button
        assert "<small>" in button


def test_run_starts_only_known_demos(client, show):
    assert client.post("/run/bad-work", headers=TOKEN).status_code == 200
    assert show.name == "bad-work"
    assert client.post("/run/rm", headers=TOKEN).status_code == 404


def test_buttons_need_the_page_token(client, show):
    assert client.post("/run/demo").status_code == 403
    assert client.post("/press", json={"action": "stop"}).status_code == 403
    assert show.name is None


def test_another_website_name_is_refused(show):
    client = TestClient(create_app(show, "secret"), base_url="http://evil.example")
    assert client.get("/").status_code == 400


def test_press_says_so_when_nothing_is_running(client, tmp_path, monkeypatch):
    monkeypatch.setattr(demos.stage, "KEYS_FOLDER", tmp_path)
    answer = client.post("/press", json={"action": "stop"}, headers=TOKEN)
    assert answer.status_code == 409


def test_press_adds_the_control_token(client, tmp_path, monkeypatch):
    (tmp_path / "control.token").write_text("network secret")
    monkeypatch.setattr(demos.stage, "KEYS_FOLDER", tmp_path)
    sent = []

    class Answer:
        def json(self):
            return {"stopped": True}

    def fake_post(url, json, timeout):
        sent.append(json)
        return Answer()

    monkeypatch.setattr(dashboard.app.httpx, "post", fake_post)
    answer = client.post("/press", json={"action": "stop"}, headers=TOKEN)
    assert answer.json() == {"stopped": True}
    assert sent == [{"action": "stop", "agent_id": None, "token": "network secret"}]


def test_made_up_history_becomes_the_starting_trust():
    receipts = [
        {"agent": "a", "customer": "made-up history", "points": 8},
        {"agent": "a", "customer": "made-up history", "points": 8},
        {"agent": "a", "customer": "school", "points": 8},
    ]
    small = make_small({"stopped": False, "agents": [], "jobs": [], "receipts": receipts})
    assert small["past"] == {"a": 16}
    assert small["receipts"] == [receipts[2]]


def test_last_state_is_kept_after_the_network_closed(tmp_path, monkeypatch):
    path = tmp_path / "last.json"
    monkeypatch.setenv("RECEIPTS_LAST_STATE", str(path))
    monkeypatch.setattr(demos.stage, "KEYS_FOLDER", tmp_path / "keys")
    stage = Stage(8123)
    stage.add_agent("Asha", ["write-questions"], ["work"], Keys(prefix="owner"))
    stage.start_network(show_diary=False)
    stage.close()

    show = Show()
    show.state_file = path
    assert show.read_state()["agents"] == []
    assert json.loads(path.read_text())["stopped"] is False
