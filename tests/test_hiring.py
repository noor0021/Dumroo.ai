"""Are the hiring rules checked by the network, not only by /discover?"""

import pytest

from network.customers import is_verified, mark_verified
from network.identity import Keys
from network.jobs import PLAN, SOLVE, WRITE
from tests.helpers import TestNetwork, questions, solutions

TWO = [("1/2 + 1/4", "3/4"), ("1/3 + 1/3", "2/3")]


@pytest.fixture
def net():
    network = TestNetwork()
    network.add_cast()
    return network


def test_every_job_leads_back_to_the_first_one(net):
    first = net.order(2)
    write_job = net.hire_writer(first)
    net.deliver(net.writer, write_job, questions(TWO))
    solve_job = net.hire_solver(write_job)

    assert first["parent_job"] is None
    assert write_job["parent_job"] == first["job_id"]
    assert solve_job["parent_job"] == first["job_id"]
    assert solve_job["checks"] == write_job["job_id"]
    for job in (first, write_job, solve_job):
        assert job["first_job"] == first["job_id"]


def test_trust_limit_can_not_be_skipped(net):
    newbie = net.join("Newbie", [PLAN, WRITE], ["work", "hire"], trust=4)
    body = {"skill": PLAN, "size": 2, "worker_id": newbie.id, "brief": ""}
    reason = net.refused(net.school, "/jobs/hire", "hire", body)
    assert "trust 4 allows jobs up to size 1" in reason

    # Lying about the size does not help: helpers get the size of the first job
    first = net.order(2)
    body = {
        "skill": WRITE,
        "size": 1,
        "worker_id": newbie.id,
        "parent_job": first["job_id"],
    }
    reason = net.refused(net.planner, "/jobs/hire", "hire", body)
    assert "this is size 2" in reason


def test_solver_can_not_share_an_owner_with_the_writer(net):
    owner = Keys(prefix="owner")
    writer = net.join("Asha", [WRITE], trust=40, owner=owner)
    friend = net.join("Asha Solver", [SOLVE], trust=90, owner=owner)
    write_job = net.hire_writer(net.order(2), writer)
    net.deliver(writer, write_job, questions(TWO))
    body = net.solver_body(write_job, friend)
    assert "same owner" in net.refused(net.planner, "/jobs/hire", "hire", body)


def test_second_solver_needs_a_third_owner(net):
    owner = Keys(prefix="owner")
    first_solver = net.join("Bina", [SOLVE], trust=40, owner=owner)
    friend = net.join("Bina Two", [SOLVE], trust=40, owner=owner)
    write_job = net.hire_writer(net.order(2))
    net.deliver(net.writer, write_job, questions(TWO))
    net.hire_solver(write_job, first_solver)
    body = net.solver_body(write_job, friend)
    assert "same owner" in net.refused(net.planner, "/jobs/hire", "hire", body)


def test_suspended_agent_can_not_be_hired(net):
    net.registry.suspend(net.planner.id, "caught cheating")
    body = {"skill": PLAN, "size": 1, "worker_id": net.planner.id, "brief": ""}
    assert "is suspended" in net.refused(net.school, "/jobs/hire", "hire", body)


def test_only_the_planner_of_a_job_can_hire_for_it(net):
    first = net.order(2)
    stranger = net.join("Stranger", [], ["hire"])
    body = {"skill": WRITE, "worker_id": net.writer.id, "parent_job": first["job_id"]}
    reason = net.refused(stranger, "/jobs/hire", "hire", body)
    assert "only the agent working on the parent job" in reason


def test_writer_and_solver_jobs_need_a_parent(net):
    for skill in (WRITE, SOLVE):
        body = {"skill": skill, "worker_id": net.writer.id}
        assert "needs a parent job" in net.refused(net.school, "/jobs/hire", "hire", body)


def test_nobody_is_hired_for_a_job_that_is_over(net):
    first = net.order(2)
    net.must(net.planner, "/jobs/hand-back", "hand-back", {"job_id": first["job_id"]})
    body = {"skill": WRITE, "worker_id": net.writer.id, "parent_job": first["job_id"]}
    assert "not being worked on" in net.refused(net.planner, "/jobs/hire", "hire", body)


def test_solver_is_only_hired_for_delivered_work_of_the_same_worksheet(net):
    first = net.order(2)
    write_job = net.hire_writer(first)
    body = net.solver_body(write_job, net.solver)
    assert "not waiting for a check" in net.refused(net.planner, "/jobs/hire", "hire", body)

    net.deliver(net.writer, write_job, questions(TWO))
    body["parent_job"] = net.order(2)["job_id"]
    assert "another worksheet" in net.refused(net.planner, "/jobs/hire", "hire", body)


def test_strange_job_requests_are_refused_without_a_crash(net):
    for body in (
        None,
        [],
        {},
        {"skill": PLAN},
        {"skill": PLAN, "size": True, "worker_id": net.planner.id},
        {"skill": PLAN, "size": 1, "worker_id": ["x"]},
        {"skill": PLAN, "size": 1, "worker_id": net.planner.id, "brief": 5},
        {"skill": ["x"], "size": 1},
        {"skill": WRITE, "parent_job": {"a": 1}},
        {"skill": SOLVE, "parent_job": net.order(1)["job_id"], "checks": 7},
    ):
        net.refused(net.planner, "/jobs/hire", "hire", body)
    for body in (None, {}, {"job_id": 5}, {"job_id": "nope"}):
        net.refused(net.planner, "/jobs/accept", "accept", body)
        net.refused(net.planner, "/jobs/deliver", "deliver", body)


def test_only_a_local_function_marks_a_customer_as_verified(net):
    assert not is_verified(net.registry.db, net.school.id)
    for route in net.client.app.routes:
        assert "verif" not in route.path
    mark_verified(net.registry.db, net.school.id)
    assert is_verified(net.registry.db, net.school.id)


def test_agent_can_not_be_hired_for_a_skill_it_does_not_have(net):
    first = net.order(1)
    body = {"skill": WRITE, "worker_id": net.solver.id, "parent_job": first["job_id"]}
    assert "does not have the skill" in net.refused(net.planner, "/jobs/hire", "hire", body)
