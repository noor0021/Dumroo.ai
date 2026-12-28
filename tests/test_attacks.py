"""Runs each real attack. The verdict must come from the state of the network."""

import socket

import pytest

import attacks.bad_work
import attacks.fake_reviews
import attacks.impersonation
import attacks.ring
import attacks.sleeper
import demos.stage
from attacks.common import give_verdict


def free_port():
    with socket.socket() as connection:
        connection.bind(("127.0.0.1", 0))
        return connection.getsockname()[1]


@pytest.fixture(autouse=True)
def safe_place(monkeypatch, tmp_path):
    monkeypatch.setenv("RECEIPTS_LLM", "replay")
    monkeypatch.setattr(demos.stage, "KEYS_FOLDER", tmp_path / "keys")


def test_one_failed_check_means_it_got_through(capsys):
    assert give_verdict([("a", True), ("b", True)]) is True
    assert "SURVIVED" in capsys.readouterr().out
    assert give_verdict([("a", True), ("b", False)]) is False
    screen = capsys.readouterr().out
    assert "GOT THROUGH" in screen
    assert "SURVIVED" not in screen


def test_impersonation_is_survived(capfd):
    assert attacks.impersonation.run(free_port()) is True
    screen = capfd.readouterr().out
    assert "message was already used" in screen
    assert "Shady: trust 40 -> 40, score 89 -> 0, active -> suspended" in screen
    assert "Chitra: trust 48 -> 48, score 91 -> 91, active -> active" in screen


def test_fake_reviews_are_survived(capfd):
    assert attacks.fake_reviews.run(free_port()) is True
    screen = capfd.readouterr().out
    assert "100 of 100 were refused" in screen
    assert "Shady: trust 40 -> 20" in screen


def test_bad_work_is_survived_and_the_worksheet_is_finished(capfd):
    assert attacks.bad_work.run(free_port()) is True
    screen = capfd.readouterr().out
    assert "Shady: false work" in screen
    assert "Shady: trust 64 -> 32" in screen
    assert "---- The worksheet ----" in screen


def test_ring_of_different_owners_earns_nothing(capfd, monkeypatch):
    monkeypatch.setattr(attacks.ring, "FAKES", 20)  # the real command uses 100
    assert attacks.ring.run(free_port()) is True
    screen = capfd.readouterr().out
    assert "60 jobs passed their check, and they paid 0 points in total" in screen
    assert "Shady: trust 40 -> 40" in screen


def test_sleeper_is_stopped_and_the_known_limit_is_shown(capfd):
    assert attacks.sleeper.run(free_port()) is True
    screen = capfd.readouterr().out
    assert "bad jobs it was hired for: 3, with 8 wrong answers" in screen
    assert "KNOWN LIMIT" in screen
