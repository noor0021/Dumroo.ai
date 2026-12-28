"""Delivering work, checking it, and keeping the Writer's answers hidden."""

import pytest

from network.jobs import SOLVE
from tests.helpers import TestNetwork, questions, solutions

GOOD = [("7/9 - 1/11", "68/99"), ("5/13 + 1/17", "98/221"), ("3/19 * 1", "3/19")]
BAD = [("1/2 + 1/4", "3/4"), ("1/2 + 1/4", "3/4"), ("1/2 + 1/4", "3/4")]


@pytest.fixture
def net():
    network = TestNetwork()
    network.add_cast()
    return network


def deliver_worksheet(net, sums=GOOD):
    """School -> Planner -> Writer delivers. Returns the Planner's and Writer's jobs."""
    first = net.order(3)
    write_job = net.hire_writer(first)
    net.deliver(net.writer, write_job, questions(sums))
    return first, write_job


def solve(net, write_job, solver, sums):
    job = net.hire_solver(write_job, solver)
    net.deliver(solver, job, solutions(sums))
    return job


def results(net, *jobs):
    found = []
    for job in jobs:
        found.append(net.job(job)["result"])
    return found


# ---- accept, hand back, deliver --------------------------------------------


def test_only_the_hired_agent_can_deliver_and_only_once(net):
    write_job = net.hire_writer(net.order(3))
    body = {"job_id": write_job["job_id"], "work": questions(GOOD)}
    assert "only the hired agent" in net.refused(
        net.solver, "/jobs/deliver", "deliver", body
    )
    net.deliver(net.writer, write_job, questions(GOOD))
    assert "can't be delivered" in net.refused(net.writer, "/jobs/deliver", "deliver", body)


def test_job_must_be_accepted_before_delivery(net):
    first = net.order(3)
    body = {"skill": "write-questions", "worker_id": net.writer.id}
    body["parent_job"] = first["job_id"]
    job = net.must(net.planner, "/jobs/hire", "hire", body)
    body = {"job_id": job["job_id"], "work": questions(GOOD)}
    assert "is offered" in net.refused(net.writer, "/jobs/deliver", "deliver", body)


def test_not_sure_closes_the_job_without_a_result(net):
    _, write_job = deliver_worksheet(net)
    job = net.hire_solver(write_job)
    net.must(net.solver, "/jobs/hand-back", "hand-back", {"job_id": job["job_id"]})
    assert net.job(job)["state"] == "handed back"
    assert net.job(job)["result"] is None
    # Another Solver can still finish it
    solve(net, write_job, net.solver2, GOOD)
    assert results(net, write_job) == ["passed"]


def test_badly_shaped_work_is_refused_and_can_be_sent_again(net):
    write_job = net.hire_writer(net.order(3))
    good = questions(GOOD)
    twice = questions(GOOD)
    twice[1]["question"] = " question NUMBER 1? "
    no_sum = questions(GOOD)
    no_sum[2]["sum"] = "a lot"
    for work in (None, [], good[:2], [1, 2, 3], twice, no_sum, solutions(GOOD)):
        body = {"job_id": write_job["job_id"], "work": work}
        net.refused(net.writer, "/jobs/deliver", "deliver", body)
    net.deliver(net.writer, write_job, good)


# ---- results ---------------------------------------------------------------


def test_good_worksheet_passes_and_the_planner_can_deliver_it(net):
    first, write_job = deliver_worksheet(net)
    body = {"job_id": first["job_id"], "work": {"write_job": write_job["job_id"]}}
    reason = net.refused(net.planner, "/jobs/deliver", "deliver", body)
    assert "has not passed" in reason

    solve_job = solve(net, write_job, net.solver, GOOD)
    net.deliver(net.planner, first, body["work"])
    assert results(net, first, write_job, solve_job) == ["passed"] * 3


def test_planner_can_not_deliver_a_worksheet_of_another_job(net):
    _, write_job = deliver_worksheet(net)
    solve(net, write_job, net.solver, GOOD)
    other = net.order(3)
    body = {"job_id": other["job_id"], "work": {"write_job": write_job["job_id"]}}
    assert "another job" in net.refused(net.planner, "/jobs/deliver", "deliver", body)


def test_solver_with_wrong_answers_is_outvoted(net):
    _, write_job = deliver_worksheet(net)
    bad_job = solve(net, write_job, net.solver, BAD)
    assert net.job(bad_job)["state"] == "delivered"  # nobody is blamed yet
    good_job = solve(net, write_job, net.solver2, GOOD)
    assert results(net, bad_job, good_job, write_job) == ["false work", "passed", "passed"]


def test_writer_with_wrong_answers_is_outvoted(net):
    _, write_job = deliver_worksheet(net, BAD)
    one = solve(net, write_job, net.solver, GOOD)
    two = solve(net, write_job, net.solver2, GOOD)
    assert results(net, write_job, one, two) == ["false work", "passed", "passed"]


def test_one_wrong_answer_is_an_honest_mistake(net):
    _, write_job = deliver_worksheet(net, [BAD[0], GOOD[1], GOOD[2]])
    solve(net, write_job, net.solver, GOOD)
    solve(net, write_job, net.solver2, GOOD)
    assert results(net, write_job) == ["honest mistake"]


def test_solver_that_contradicts_itself_does_not_hurt_the_writer(net):
    _, write_job = deliver_worksheet(net)
    broken = [("1/2 + 1/4", "1/9"), ("1/2 + 1/4", "1/9"), GOOD[2]]
    bad_job = solve(net, write_job, net.solver, broken)
    assert results(net, bad_job, write_job) == ["false work", None]
    good_job = solve(net, write_job, net.solver2, GOOD)
    assert results(net, good_job, write_job) == ["passed", "passed"]


def test_three_different_answers_blame_nobody_and_prove_nothing(net):
    _, write_job = deliver_worksheet(net)
    one = solve(net, write_job, net.solver, [BAD[0], GOOD[1], GOOD[2]])
    two = solve(net, write_job, net.solver2, [("1/5 + 1/5", "2/5"), GOOD[1], GOOD[2]])
    assert results(net, one, two, write_job) == ["not confirmed", "not confirmed", None]


def test_late_solver_is_refused_when_the_check_is_over(net):
    _, write_job = deliver_worksheet(net)
    late = net.hire_solver(write_job, net.solver)
    solve(net, write_job, net.solver2, GOOD)
    body = {"job_id": late["job_id"], "work": solutions(BAD)}
    assert "already over" in net.refused(net.solver, "/jobs/deliver", "deliver", body)
    assert results(net, write_job) == ["passed"]


# ---- the Solver must not see the Writer's answers --------------------------


def everything_a_solver_can_read(net, solver):
    """The text of every public page, plus every signed answer the Solver can get."""
    job_ids = []
    for row in net.registry.db.execute("SELECT job_id FROM jobs"):
        job_ids.append(row["job_id"])

    text = ""
    for route in net.client.app.routes:
        if "GET" not in route.methods:
            continue
        for job_id in job_ids:
            path = route.path.replace("{job_id}", job_id).replace("{agent_id}", solver.id)
            text += net.client.get(path).text
    text += net.send(solver, "/jobs/mine", "mine", {}).text
    for job_id in job_ids:
        for name in ("accept", "deliver", "hand-back"):
            if name == "hand-back" and solver is net.solver3:
                continue  # it still needs its job
            text += net.send(solver, "/jobs/" + name, name, {"job_id": job_id}).text
    return text


def assert_hidden(text, sums):
    for sum_text, answer in sums:
        assert sum_text not in text
        assert answer not in text


def test_solver_never_sees_the_writers_sums_or_answers_before_the_check_is_over(net):
    write_job = net.hire_writer(net.order(3))
    # A refused delivery is written in the public log. It must not leak either.
    almost = questions(GOOD)
    almost[0]["answer"] = "68/99 kg"
    body = {"job_id": write_job["job_id"], "work": almost}
    net.refused(net.writer, "/jobs/deliver", "deliver", body)
    net.deliver(net.writer, write_job, questions(GOOD))

    # 1. A freshly hired Solver
    net.hire_solver(write_job, net.solver3)
    text = everything_a_solver_can_read(net, net.solver3)
    assert "Question number 1?" in text
    assert_hidden(text, GOOD)

    # 2. After its own delivery, during a dispute
    solve(net, write_job, net.solver, BAD)
    assert_hidden(everything_a_solver_can_read(net, net.solver), GOOD)
    # The next Solver can't see the first Solver's answers either
    assert_hidden(everything_a_solver_can_read(net, net.solver3), GOOD + BAD)

    # 3. When the check is over, everyone may see it
    solve(net, write_job, net.solver2, GOOD)
    assert GOOD[0][0] in everything_a_solver_can_read(net, net.solver3)


def test_solver_job_holds_words_only(net):
    _, write_job = deliver_worksheet(net)
    net.hire_solver(write_job)
    for job in net.must(net.solver, "/jobs/mine", "mine", {}):
        assert job["skill"] == SOLVE
        assert job["work"] is None
        assert job["questions"] == [
            "Question number 1?",
            "Question number 2?",
            "Question number 3?",
        ]
