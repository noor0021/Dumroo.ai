"""Runs the real demo with real programs, on a free port."""

import socket
import subprocess
import sys

import pytest

import demos.worksheet
from demos.stage import Stage


def free_port():
    with socket.socket() as connection:
        connection.bind(("127.0.0.1", 0))
        return connection.getsockname()[1]


@pytest.fixture(autouse=True)
def replay_mode(monkeypatch):
    monkeypatch.setenv("RECEIPTS_LLM", "replay")


def test_demo_finishes_the_worksheet(capfd):
    questions = demos.worksheet.run(free_port())
    screen = capfd.readouterr().out
    assert len(questions) == 8
    assert "REPLAY MODE" in screen
    assert "MADE-UP HISTORY" in screen
    assert "Asha Solver: has the same owner" in screen
    assert "Closed all 8 programs." in screen


def test_every_program_is_closed_even_after_an_error(monkeypatch):
    stages = []

    def broken(stage, count):
        stages.append(stage)
        raise RuntimeError("something went wrong")

    monkeypatch.setattr(Stage, "wait_for_agents", broken)
    with pytest.raises(RuntimeError):
        demos.worksheet.run(free_port())
    assert len(stages[0].programs) == 8
    for program in stages[0].programs:
        assert program.poll() is not None
    assert not stages[0].folder.exists()


def test_record_without_settings_explains_what_is_missing(tmp_path):
    code = (
        "import llm, pathlib, demos.record;"
        f"llm.ROOT = pathlib.Path({str(tmp_path)!r});"  # so the real .env is never read
        "demos.record.run()"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, env={}, timeout=30
    )
    assert "LLM_BASE_URL is missing" in result.stderr
