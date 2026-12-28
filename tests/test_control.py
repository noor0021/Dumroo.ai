"""Can a human stop everything, even in the middle of a job?"""

import socket
import stat
import threading
import time

import pytest

import demos.control
import demos.stage
from agents.school import get_questions, order_worksheet
from demos.stage import Stage
from demos.worksheet import BRIEF, SIZE, add_cast
from network.jobs import SOLVE, WRITE
from network.start import make_control_token
from tests.helpers import TestNetwork, questions, solutions

GOOD = [("7/9 - 1/11", "68/99"), ("5/13 + 1/17", "98/221")]


@pytest.fixture
def net():
    network = TestNetwork()
    network.add_cast()
    return network


# ---- stop and start --------------------------------------------------------


def test_stopped_network_refuses_every_action(net):
    net.press("stop")
    count = 0
    for route in net.client.app.routes:
        if "POST" in route.methods and route.path != "/control":
            answer = net.send(net.planner, route.path, "anything", {})
            assert answer.status_code == 503, route.path
            assert answer.json() == {"refused": "a human stopped the network"}
            count += 1
    assert count >= 9


def test_job_in_the_middle_stays_unfinished_until_start(net):
    write_job = net.hire_writer(net.order(2))
    net.deliver(net.writer, write_job, questions(GOOD))
    solve_job = net.hire_solver(write_job)
    receipts = net.receipts.all()

    net.press("stop")
    body = {"job_id": solve_job["job_id"], "work": solutions(GOOD)}
    assert net.send(net.solver, "/jobs/deliver", "deliver", body).status_code == 503
    assert net.job(solve_job)["state"] == "accepted"
    assert net.job(write_job)["result"] is None
    assert net.receipts.all() == receipts
    assert net.client.get("/state").json()["stopped"] is True

    net.press("start")
    net.deliver(net.solver, solve_job, solutions(GOOD))
    assert net.job(write_job)["result"] == "passed"


def test_stop_twice_needs_only_one_start(net):
    net.press("stop")
    net.press("stop")
    net.press("start")
    assert net.client.get("/state").json()["stopped"] is False


# ---- pause and resume ------------------------------------------------------


def test_paused_agent_can_do_nothing_and_others_go_on(net):
    first = net.order(2)
    write_job = net.hire_writer(first)
    net.press("pause", net.writer)

    body = {"job_id": write_job["job_id"], "work": questions(GOOD)}
    answer = net.send(net.writer, "/jobs/deliver", "deliver", body)
    assert answer.status_code == 503
    assert answer.json() == {"refused": "a human paused this agent"}
    assert net.send(net.writer, "/agents", "register", {}).status_code == 503
    net.must(net.solver, "/jobs/mine", "mine", {})

    net.press("resume", net.writer)
    net.deliver(net.writer, write_job, questions(GOOD))


def test_paused_agent_is_not_suggested_or_hired(net):
    first = net.order(2)
    net.press("pause", net.writer)
    found = net.must(net.planner, "/discover", "discover", {"skill": WRITE, "size": 2})
    assert found["shortlist"] == []
    assert found["passed_over"][0]["reason"] == "is paused by a human"
    body = {"skill": WRITE, "worker_id": net.writer.id, "parent_job": first["job_id"]}
    assert "paused" in net.refused(net.planner, "/jobs/hire", "hire", body)


def test_resume_does_not_lift_a_suspension(net):
    net.registry.suspend(net.solver.id, "caught cheating")
    net.press("pause", net.solver)
    net.press("resume", net.solver)
    assert "suspended" in net.refused(net.solver, "/jobs/mine", "mine", {})


# ---- the token -------------------------------------------------------------


def test_buttons_need_the_right_token(net):
    for token in (None, "", "wrong", 5, ["the-secret-token"], "é\ud800"):
        text = '{"action": "stop"}'
        if token is not None:
            import json

            text = json.dumps({"action": "stop", "token": token})
        answer = net.client.post("/control", content=text)
        assert answer.status_code in (401, 422), token
    assert net.client.get("/state").json()["stopped"] is False


def test_strange_button_requests_are_refused(net):
    for action, agent_id in (("explode", None), ("pause", None), ("pause", "x"), ("pause", 5)):
        body = {"token": net.token, "action": action, "agent_id": agent_id}
        assert net.client.post("/control", json=body).status_code == 403


def test_every_start_makes_a_new_private_token(tmp_path):
    path = tmp_path / "keys" / "control.token"
    first = make_control_token(path)
    second = make_control_token(path)
    assert first != second
    assert path.read_text() == second
    assert len(second) == 64
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


# ---- /state ----------------------------------------------------------------


def test_state_has_everything_the_web_page_needs(net):
    write_job = net.hire_writer(net.order(2))
    net.press("pause", net.solver3)
    net.registry.suspend(net.solver2.id, "caught cheating")
    state = net.client.get("/state").json()

    shown = {}
    for agent in state["agents"]:
        shown[agent["name"]] = agent
    assert shown["Solver"]["status"] == "active"
    assert shown["Solver"]["skills"] == [{"skill": SOLVE, "trust": 40, "score": 89}]
    assert shown["Solver Three"]["status"] == "paused"
    assert shown["Solver Two"]["status"] == "suspended"
    assert shown["Solver Two"]["skills"][0]["score"] == 0
    assert state["jobs"][-1]["job_id"] == write_job["job_id"]
    assert len(state["receipts"]) == 5
    assert state["reviews"] == []
    assert state["log"][-1]["details"]["text"] == "a human pressed pause for Solver Three"


def test_state_never_shows_secrets_or_unchecked_answers(net):
    write_job = net.hire_writer(net.order(2))
    net.deliver(net.writer, write_job, questions(GOOD))
    solve_job = net.hire_solver(write_job)
    net.client.post("/control", json={"token": "wrong-guess", "action": "stop"})
    text = net.client.get("/state").text

    assert net.token not in text
    assert "wrong-guess" not in text
    for agent in (net.writer, net.solver, net.school):
        assert agent._signing_key.encode().hex() not in text
    assert net.receipts.keys._signing_key.encode().hex() not in text
    for sum_text, answer in GOOD:
        assert sum_text not in text
        assert answer not in text

    net.deliver(net.solver, solve_job, solutions(GOOD))
    assert GOOD[0][0] in net.client.get("/state").text  # checked, so now it is public


# ---- with real programs ----------------------------------------------------


def test_stop_in_the_middle_of_a_real_worksheet(monkeypatch, tmp_path, capfd):
    monkeypatch.setenv("RECEIPTS_LLM", "replay")
    monkeypatch.setenv("RECEIPTS_DELAY", "0.8")
    monkeypatch.setattr(demos.stage, "KEYS_FOLDER", tmp_path / "keys")
    with socket.socket() as connection:
        connection.bind(("127.0.0.1", 0))
        port = connection.getsockname()[1]

    finished = []
    stage = Stage(port)
    try:
        school, programs = add_cast(stage)
        stage.start_everything(school, programs)

        def order():
            finished.append(order_worksheet(school, BRIEF, SIZE))

        thread = threading.Thread(target=order)
        thread.start()
        while len(stage.read_state()["jobs"]) < 2:  # until the Writer is hired
            time.sleep(0.02)

        demos.control.press("stop", url=stage.url)
        time.sleep(1.5)  # enough for the Writer to finish, if it could
        jobs = stage.read_state()["jobs"]
        assert len(jobs) == 2
        for job in jobs:
            assert job["state"] in ("offered", "accepted")
        assert finished == []

        demos.control.press("start", url=stage.url)
        thread.join(timeout=20)
        assert len(get_questions(school, finished[0])) == 8
    finally:
        stage.close()
    assert "a human stopped the network, so I wait" in capfd.readouterr().out


def test_button_command_explains_problems(monkeypatch, tmp_path):
    monkeypatch.setattr(demos.stage, "KEYS_FOLDER", tmp_path)
    with pytest.raises(SystemExit, match="No network is running"):
        demos.control.press("stop", url="http://127.0.0.1:9")
