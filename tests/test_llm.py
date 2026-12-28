"""Replay, live and record. The "real" model here is a small fake web server."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import llm


@pytest.fixture
def fake_model(monkeypatch, tmp_path):
    """An OpenAI-compatible server on this computer. Tests set the reply text."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers["Content-Length"])
            server.requests.append(json.loads(self.rfile.read(length)))
            server.paths.append(self.path)
            server.keys.append(self.headers["Authorization"])
            status = server.status
            if server.busy > 0:
                server.busy -= 1
                status = 429
            self.send_response(status)
            self.send_header("Retry-After", "7.5")
            self.end_headers()
            body = {"choices": [{"message": {"content": server.reply}}]}
            self.wfile.write(json.dumps(body).encode())

        def log_message(self, *arguments):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.requests, server.paths, server.keys = [], [], []
    server.status = 200
    server.busy = 0  # answer "too many requests" this many times
    server.reply = "[]"
    threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True).start()

    monkeypatch.setattr(llm, "ROOT", tmp_path)  # so the real .env is never read
    monkeypatch.setenv("RECEIPTS_LLM", "live")
    monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("LLM_API_KEY", "secret-key")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("LLM_CALLS_FILE", str(tmp_path / "calls.txt"))
    monkeypatch.setenv("LLM_SAVE_TO", str(tmp_path / "saved.json"))
    yield server
    server.shutdown()


def test_replay_is_the_default_and_says_so(monkeypatch):
    monkeypatch.delenv("RECEIPTS_LLM", raising=False)
    monkeypatch.setattr(llm, "RECORDED_FILE", llm.ROOT / "no-such-file")
    assert "REPLAY MODE" in llm.describe_mode()
    assert "written by hand" in llm.describe_mode()
    plan = llm.ask("plan", {"brief": "8 Grade 6 fraction word problems", "size": 8})
    assert len(plan) == 8
    with pytest.raises(llm.LLMError, match="no saved reply"):
        llm.ask("plan", {"brief": "something new", "size": 8})


def test_live_mode_asks_the_model(fake_model):
    fake_model.reply = 'Sure!\n```json\n[{"sum": "1/2", "answer": "1/2"}]\n```'
    assert llm.ask("solve", {"questions": ["Half?"]}) == [{"sum": "1/2", "answer": "1/2"}]
    assert fake_model.paths == ["/v1/chat/completions"]
    assert fake_model.keys == ["Bearer secret-key"]
    assert fake_model.requests[0]["model"] == "test-model"
    assert "Half?" in fake_model.requests[0]["messages"][0]["content"]
    assert "LIVE MODE" in llm.describe_mode()


def test_not_sure_or_unreadable_replies_give_nothing(fake_model):
    for reply in ("NOT SURE", "[broken", "][", ""):
        fake_model.reply = reply
        assert llm.ask("solve", {"questions": ["Half?"]}) is None


def test_errors_never_show_the_key(fake_model):
    fake_model.status = 401
    with pytest.raises(llm.LLMError) as error:
        llm.ask("solve", {"questions": []})
    assert "401" in str(error.value)
    assert "secret-key" not in str(error.value)


def test_busy_model_is_asked_again_after_waiting(fake_model, monkeypatch):
    waits = []
    monkeypatch.setattr(llm.time, "sleep", waits.append)
    fake_model.busy = 2
    fake_model.reply = '["ok"]'
    assert llm.ask("plan", {"brief": "x", "size": 1}) == ["ok"]
    assert waits == [7.5, 7.5]


def test_model_that_stays_busy_is_an_honest_failure(fake_model, monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda seconds: None)
    fake_model.busy = 100
    with pytest.raises(llm.LLMError, match="429"):
        llm.ask("plan", {"brief": "x", "size": 1})
    assert len(fake_model.requests) == llm.MAX_WAITS


def test_limit_of_30_calls_per_run(fake_model):
    for _ in range(30):
        llm.ask("solve", {"questions": []})
    with pytest.raises(llm.LLMError, match="limit of 30 calls"):
        llm.ask("solve", {"questions": []})
    assert len(fake_model.requests) == 30


def test_settings_come_from_env_file(monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "ROOT", tmp_path)
    for name in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL"):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(llm.LLMError, match="LLM_BASE_URL is missing"):
        llm.read_settings()
    text = '# mine\nLLM_BASE_URL=http://x/v1\nLLM_API_KEY="a=b"\nLLM_MODEL = m\n'
    (tmp_path / ".env").write_text(text)
    assert llm.read_settings() == {
        "LLM_BASE_URL": "http://x/v1",
        "LLM_API_KEY": "a=b",
        "LLM_MODEL": "m",
    }


def test_recorded_replies_can_be_replayed(fake_model, monkeypatch, tmp_path):
    monkeypatch.setenv("RECEIPTS_LLM", "record")
    fake_model.reply = '["old"]'
    llm.ask("plan", {"brief": "x", "size": 1})
    fake_model.reply = '["new"]'
    llm.ask("plan", {"brief": "x", "size": 1})

    monkeypatch.setenv("RECEIPTS_LLM", "replay")
    monkeypatch.setattr(llm, "RECORDED_FILE", tmp_path / "saved.json")
    assert llm.ask("plan", {"brief": "x", "size": 1}) == ["new"]
    assert "real model test-model" in llm.describe_mode()
