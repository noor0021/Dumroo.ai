"""Reviews need a receipt, and fake ones backfire."""

import pytest

from network.customers import mark_verified
from network.identity import Keys
from network.jobs import SOLVE, WRITE
from tests.helpers import TestNetwork, questions, solutions

GOOD = [("1/2 + 1/4", "3/4")]


@pytest.fixture
def net():
    network = TestNetwork()
    network.add_cast(trust=40)
    mark_verified(network.registry.db, network.school.id)
    return network


def finish_check(net, solver, size=1):
    """The Planner hires this Solver for a job that passes. Returns its receipt ID."""
    write_job = net.hire_writer(net.order(size))
    net.deliver(net.writer, write_job, questions(GOOD))
    job = net.hire_solver(write_job, solver)
    net.deliver(solver, job, solutions(GOOD))
    for receipt in net.receipts.all():
        if receipt["job"] == job["job_id"]:
            return receipt["receipt_id"]


def review(about, receipt_id=None, stars=5):
    return {"about": about.id, "stars": stars, "receipt_id": receipt_id}


def refuse_review(net, reviewer, body):
    return net.refused(reviewer, "/reviews", "review", body)


def is_suspended(net, agent):
    return net.registry.get(agent.id)["suspended_because"] is not None


def test_review_with_a_receipt_is_saved_once(net):
    receipt_id = finish_check(net, net.solver)
    body = review(net.solver, receipt_id, 4)
    net.must(net.planner, "/reviews", "review", body)
    assert "already reviewed" in refuse_review(net, net.planner, body)

    reviews = net.client.get("/state").json()["reviews"]
    assert len(reviews) == 1
    assert reviews[0]["stars"] == 4


def test_receipt_must_be_about_a_job_of_these_two(net):
    receipt_id = finish_check(net, net.solver)
    # The Writer worked on the same worksheet, but did not hire the Solver
    assert "needs a receipt" in refuse_review(net, net.writer, review(net.solver, receipt_id))
    # The Planner has a receipt about the Solver, not about the Writer
    assert "needs a receipt" in refuse_review(net, net.planner, review(net.writer, receipt_id))
    # Made-up history is not a job
    made_up = net.receipts.all()[0]["receipt_id"]
    assert "needs a receipt" in refuse_review(net, net.planner, review(net.planner, made_up))


def test_reviews_never_change_trust(net):
    receipt_id = finish_check(net, net.solver)
    before = net.trust_of(net.solver, SOLVE)
    net.must(net.planner, "/reviews", "review", review(net.solver, receipt_id, 1))
    assert net.trust_of(net.solver, SOLVE) == before


def find_names(net):
    body = {"skill": SOLVE, "size": 5}
    names = []
    for agent in net.must(net.planner, "/discover", "discover", body)["shortlist"]:
        names.append(agent["name"])
    return names


def test_stars_only_break_ties(net):
    first = finish_check(net, net.solver)
    second = finish_check(net, net.solver2)
    assert find_names(net) == ["Solver", "Solver Two", "Solver Three"]  # 41, 41, 40
    net.must(net.planner, "/reviews", "review", review(net.solver, first, 1))
    net.must(net.planner, "/reviews", "review", review(net.solver2, second, 5))
    assert find_names(net) == ["Solver Two", "Solver", "Solver Three"]


def test_stars_from_unverified_orders_do_not_break_ties(net):
    net.school = net.join("Stranger", [], ["hire"])
    receipt_id = finish_check(net, net.solver3)
    net.must(net.planner, "/reviews", "review", review(net.solver3, receipt_id, 5))
    assert find_names(net) == ["Solver", "Solver Two", "Solver Three"]


def test_an_owner_can_not_review_its_own_agents(net):
    owner = Keys(prefix="owner")
    planner = net.join("My Planner", ["plan-worksheet"], ["hire", "work"], 40, owner)
    solver = net.join("My Solver", [SOLVE], trust=40, owner=owner)
    net.planner = planner
    receipt_id = finish_check(net, solver)
    assert "its own agents" in refuse_review(net, planner, review(solver, receipt_id))
    assert not is_suspended(net, planner)


# ---- fake reviews ----------------------------------------------------------


def test_three_fakes_of_the_same_owner_backfire_once(net):
    owner = Keys(prefix="owner")
    bad = net.join("Bad", [SOLVE], trust=40, owner=owner)
    fakes = []
    for number in range(5):
        fakes.append(net.join(f"Fake {number}", ["cheer"], owner=owner))

    refuse_review(net, fakes[0], review(bad))
    refuse_review(net, fakes[1], review(bad))
    assert net.trust_of(bad, SOLVE) == 40
    assert not is_suspended(net, fakes[0])

    refuse_review(net, fakes[2], review(bad))
    assert net.trust_of(bad, SOLVE) == 20
    refuse_review(net, fakes[3], review(bad))
    refuse_review(net, fakes[4], review(bad))
    assert net.trust_of(bad, SOLVE) == 20  # halved once, not for every fake
    for fake in fakes:
        assert is_suspended(net, fake)
    assert net.client.get("/state").json()["reviews"] == []


def test_strangers_can_not_frame_an_agent_with_fake_reviews(net):
    for number in range(5):
        stranger = net.join(f"Stranger {number}", ["cheer"])
        refuse_review(net, stranger, review(net.solver))
        assert not is_suspended(net, stranger)
    assert net.trust_of(net.solver, SOLVE) == 40


def test_removing_a_skill_does_not_save_its_trust(net):
    from network.identity import sign_message
    from network.registry import sign_profile

    owner = Keys(prefix="owner")
    bad = net.join("Bad", [SOLVE], trust=40, owner=owner)
    fakes = []
    for number in range(3):
        fakes.append(net.join(f"Fake {number}", ["cheer"], owner=owner))
    without = sign_profile(owner, bad.id, "Bad", ["other"], ["work"], version=2)
    net.registry.register(sign_message(bad, "register", without))
    for fake in fakes:
        refuse_review(net, fake, review(bad))
    again = sign_profile(owner, bad.id, "Bad", [SOLVE], ["work"], version=3)
    net.registry.register(sign_message(bad, "register", again))
    assert net.trust_of(bad, SOLVE) == 20


def test_unused_skill_does_not_get_a_trusted_agent_suspended(net):
    owner = Keys(prefix="owner")
    bad = net.join("Bad", [SOLVE, WRITE], owner=owner)
    net.receipts.add_made_up_history(bad.id, SOLVE, 5, 8)
    for number in range(3):
        fake = net.join(f"Fake {number}", ["cheer"], owner=owner)
        refuse_review(net, fake, review(bad))
    assert net.trust_of(bad, SOLVE) == 20
    assert not is_suspended(net, bad)


def test_strange_reviews_are_refused_without_a_crash(net):
    for body in (
        None,
        {},
        {"about": 5},
        {"about": net.solver.id},
        {"about": net.solver.id, "stars": 6},
        {"about": net.solver.id, "stars": True},
        {"about": net.solver.id, "stars": 5, "text": "x" * 201},
        {"about": net.solver.id, "stars": 5, "receipt_id": ["x"]},
    ):
        refuse_review(net, net.planner, body)


# ---- newcomers -------------------------------------------------------------


def fail_once(net, solver):
    """One wrong answer on a size-1 job, outvoted by a second Solver."""
    write_job = net.hire_writer(net.order(1))
    net.deliver(net.writer, write_job, questions(GOOD))
    net.deliver(solver, net.hire_solver(write_job, solver), solutions([("1 + 1", "2")]))
    net.deliver(net.solver2, net.hire_solver(write_job, net.solver2), solutions(GOOD))


def first_name(net):
    found = net.must(net.planner, "/discover", "discover", {"skill": SOLVE, "size": 1})
    return found["shortlist"][0]["name"]


def test_newcomer_loses_its_place_after_three_failed_jobs(net):
    newbie = net.join("Newbie", [SOLVE])
    for _ in range(3):
        assert first_name(net) == "Newbie"
        fail_once(net, newbie)
    assert first_name(net) == "Solver Two"


def test_enemies_can_not_take_a_newcomers_place(net):
    newbie = net.join("Newbie", [SOLVE])
    net.school = net.join("Stranger", [], ["hire"])
    for _ in range(4):
        fail_once(net, newbie)
    assert first_name(net) == "Newbie"
