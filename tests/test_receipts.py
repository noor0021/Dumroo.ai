"""Are receipts real, and is trust counted from them correctly?"""

import json

import pytest

from network.customers import mark_verified
from network.identity import Keys, signature_ok
from network.jobs import PLAN, SOLVE, WRITE
from network.trust import count_trust, get_score, job_limit
from tests.helpers import TestNetwork, questions, solutions

GOOD = [("1/2 + 1/4", "3/4"), ("1/3 + 1/3", "2/3")]
BAD = [("1/5 + 1/5", "2/5"), ("1/7 + 1/7", "2/7")]


@pytest.fixture
def net():
    network = TestNetwork()
    network.add_cast(trust=40)
    mark_verified(network.registry.db, network.school.id)
    return network


def finish_worksheet(net, school=None):
    """A whole order that passes. Returns the Planner's job."""
    first = net.order(2, school)
    write_job = net.hire_writer(first)
    net.deliver(net.writer, write_job, questions(GOOD))
    net.deliver(net.solver, net.hire_solver(write_job), solutions(GOOD))
    net.deliver(net.planner, first, {"write_job": write_job["job_id"]})
    return first


# ---- sums ------------------------------------------------------------------


def make(result, points=0):
    return {"result": result, "points": points}


def test_trust_is_counted_in_order():
    assert count_trust([]) == 0
    assert count_trust([make("passed", 8), make("passed", 4)]) == 12
    assert count_trust([make("passed", 8), make("false work"), make("passed", 4)]) == 8
    assert count_trust([make("false work"), make("passed", 8)]) == 8
    assert count_trust([make("passed", 8), make("fake reviews")]) == 4


def test_mistakes_and_unconfirmed_work_change_nothing():
    receipts = [make("passed", 8), make("honest mistake"), make("not confirmed")]
    assert count_trust(receipts) == 8


def test_job_limit_is_a_quarter_of_trust():
    assert [job_limit(0), job_limit(7.9), job_limit(8), job_limit(41)] == [1, 1, 2, 10]


def test_score():
    assert [get_score(0, None), get_score(5, None), get_score(45, None)] == [0, 50, 90]
    assert get_score(1000, "cheated") == 0


# ---- signed receipts -------------------------------------------------------


def test_receipt_says_what_happened_and_is_signed(net):
    first = finish_worksheet(net)
    receipt = net.receipts.all()[-1]
    assert receipt["first_job"] == first["job_id"]
    assert receipt["job"] == first["job_id"]
    assert receipt["agent"] == net.planner.id
    assert receipt["skill"] == PLAN
    assert receipt["result"] == "passed"
    assert receipt["points"] == 2
    assert receipt["customer"] == net.school.id
    assert receipt["time"] > 0

    row = net.registry.db.execute("SELECT * FROM receipts ORDER BY rowid DESC").fetchone()
    public_key = net.client.get("/state").json()["network_public_key"]
    assert signature_ok(json.loads(row["data"]), row["signature"], public_key)


def change_receipt(net, receipt_id, **changes):
    """Edit a receipt in the database, like someone who got into the computer."""
    row = net.registry.db.execute(
        "SELECT data FROM receipts WHERE receipt_id = ?", (receipt_id,)
    ).fetchone()
    data = json.loads(row["data"])
    data.update(changes)
    net.registry.db.execute(
        "UPDATE receipts SET data = ? WHERE receipt_id = ?", (json.dumps(data), receipt_id)
    )


def test_changed_receipt_fails_its_check_and_is_not_counted(net):
    receipt_id = net.receipts.all()[0]["receipt_id"]
    agent = net.receipts.get(receipt_id)["agent"]
    skill = net.receipts.get(receipt_id)["skill"]
    change_receipt(net, receipt_id, points=1000)
    assert net.receipts.get(receipt_id) is None
    assert net.receipts.of_agent(agent, skill) == []


def test_copied_receipt_does_not_count_twice(net):
    db = net.registry.db
    db.execute(
        "INSERT INTO receipts SELECT 'copy', agent, skill, data, signature FROM receipts"
        " WHERE agent = ?",
        (net.writer.id,),
    )
    db.execute(
        "INSERT INTO receipts SELECT 'other', ?, skill, data, signature FROM receipts"
        " WHERE agent = ? LIMIT 1",
        (net.solver.id, net.writer.id),
    )
    assert net.trust_of(net.writer, WRITE) == 40
    assert net.receipts.of_agent(net.solver.id, WRITE) == []


def test_receipt_signed_by_someone_else_is_not_counted(net):
    row = net.registry.db.execute("SELECT * FROM receipts").fetchone()
    data = json.loads(row["data"])
    data["points"] = 1000
    net.registry.db.execute(
        "UPDATE receipts SET data = ?, signature = ? WHERE receipt_id = ?",
        (json.dumps(data), Keys().sign(data), row["receipt_id"]),
    )
    assert net.receipts.get(row["receipt_id"]) is None


# ---- earning ---------------------------------------------------------------


def test_everyone_on_a_passed_worksheet_earns_its_size(net):
    finish_worksheet(net)
    assert net.trust_of(net.planner, PLAN) == 42
    assert net.trust_of(net.writer, WRITE) == 42
    assert net.trust_of(net.solver, SOLVE) == 42


def test_unverified_customer_creates_no_trust(net):
    stranger = net.join("Stranger", [], ["hire"])
    finish_worksheet(net, stranger)
    assert net.trust_of(net.planner, PLAN) == 40
    assert net.trust_of(net.writer, WRITE) == 40
    assert net.trust_of(net.solver, SOLVE) == 40
    assert net.receipts.all()[-1]["verified_customer"] is False


def test_each_skill_is_paid_once_per_first_job(net):
    first = net.order(2)
    for _ in range(3):
        write_job = net.hire_writer(first)
        net.deliver(net.writer, write_job, questions(GOOD))
        net.deliver(net.solver, net.hire_solver(write_job), solutions(GOOD))
    assert net.trust_of(net.writer, WRITE) == 42
    assert net.trust_of(net.solver, SOLVE) == 42
    # A new first job pays again
    finish_worksheet(net)
    assert net.trust_of(net.writer, WRITE) == 44


def test_trust_is_separate_for_each_skill(net):
    both = net.join("Both", [WRITE, SOLVE], trust=0)
    net.receipts.add_made_up_history(both.id, WRITE, 5, 8)
    assert net.trust_of(both, WRITE) == 40
    assert net.trust_of(both, SOLVE) == 0


def test_made_up_history_says_so(net):
    for receipt in net.receipts.all():
        assert receipt["customer"] == "made-up history"
        assert receipt["verified_customer"] is False


# ---- losing ----------------------------------------------------------------


def do_false_work(net, solver):
    """Solver gives two wrong answers and the second Solver outvotes it."""
    write_job = net.hire_writer(net.order(2))
    net.deliver(net.writer, write_job, questions(GOOD))
    net.deliver(solver, net.hire_solver(write_job, solver), solutions(BAD))
    good_job = net.hire_solver(write_job, net.solver2)
    net.deliver(net.solver2, good_job, solutions(GOOD))


def test_false_work_halves_trust_only_in_that_skill(net):
    both = net.join("Both", [WRITE, SOLVE], trust=40)
    do_false_work(net, both)
    assert net.trust_of(both, SOLVE) == 20
    assert net.trust_of(both, WRITE) == 40
    assert net.registry.get(both.id)["suspended_because"] is None


def test_trust_below_1_after_a_penalty_means_suspended(net):
    # Hired twice while trusted, so the second penalty comes after the first
    weak = net.join("Weak", [SOLVE], trust=8)
    net.receipts.write(weak.id, SOLVE, "false work")
    net.receipts.write(weak.id, SOLVE, "false work")
    net.receipts.write(weak.id, SOLVE, "false work")
    assert net.trust_of(weak, SOLVE) == 1
    write_job = net.hire_writer(net.order(1))
    net.deliver(net.writer, write_job, questions(GOOD[:1]))
    job = net.hire_solver(write_job, weak)
    assert net.registry.get(weak.id)["suspended_because"] is None

    # A one-question job can't be false work, so finish it as the network would
    from network.control import EventLog
    from network.jobs import Jobs
    from network.reputation import Reputation

    jobs = Jobs(net.registry.db)
    reputation = Reputation(net.registry, jobs, net.receipts, EventLog(net.registry.db))
    reputation.give_receipt(jobs.get(job["job_id"]), "false work", 2)
    assert "below 1" in net.registry.get(weak.id)["suspended_because"]


def test_not_sure_changes_nothing(net):
    write_job = net.hire_writer(net.order(2))
    net.deliver(net.writer, write_job, questions(GOOD))
    job = net.hire_solver(write_job)
    before = net.receipts.all()
    net.must(net.solver, "/jobs/hand-back", "hand-back", {"job_id": job["job_id"]})
    assert net.receipts.all() == before
    assert net.trust_of(net.solver, SOLVE) == 40


def test_lost_trust_means_smaller_jobs(net):
    small = net.join("Small", [SOLVE], trust=8)
    do_false_work(net, small)  # 8 -> 4
    write_job = net.hire_writer(net.order(2))
    net.deliver(net.writer, write_job, questions(GOOD))
    body = net.solver_body(write_job, small)
    reason = net.refused(net.planner, "/jobs/hire", "hire", body)
    assert "allows jobs up to size 1" in reason
