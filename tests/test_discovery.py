"""Does the network suggest the right partners, and say why?"""

from fastapi.testclient import TestClient

from network.discovery import find_partners, why_not
from network.identity import Keys, sign_message
from network.registry import Registry, sign_profile
from network.server import create_app


def make_agent(name, skill="solve", owner="owner_b"):
    """A plain agent that may work. Tests change what they need."""
    return {
        "agent_id": name,
        "name": name,
        "owner_id": owner,
        "skills": [skill],
        "permissions": ["work"],
        "looks_like": None,
        "suspended_because": None,
    }


def search(points, size):
    """Search among agents with these trust points, like {"Asha": 20}."""
    agents = []
    for name in points:
        agents.append(make_agent(name))

    def trust_of(agent_id, skill):
        return points[agent_id]

    return find_partners(agents, trust_of, "planner", "solve", size)


def get_names(agents):
    names = []
    for agent in agents:
        names.append(agent["name"])
    return names


# ---- why_not: each reason --------------------------------------------------


def test_suitable_agent_has_no_problem():
    assert why_not(make_agent("Asha"), 20, 5, "planner", []) is None


def test_suspended_agent_is_passed_over():
    agent = make_agent("Shady")
    agent["suspended_because"] = "caught cheating"
    assert why_not(agent, 20, 1, "planner", []) == "is suspended: caught cheating"


def test_agent_without_work_permission_is_passed_over():
    agent = make_agent("Asha")
    agent["permissions"] = ["hire"]
    assert why_not(agent, 20, 1, "planner", []) == "is not allowed to take work"


def test_agent_with_same_owner_is_passed_over():
    agent = make_agent("Asha", owner="owner_a")
    reason = why_not(agent, 20, 1, "planner", ["owner_a"])
    assert reason == "has the same owner as someone already on this job"


def test_agent_with_too_little_trust_is_passed_over():
    agent = make_agent("Asha")
    # The limit is a quarter of trust, so 20 trust allows size 5 but not 6
    assert why_not(agent, 20, 5, "planner", []) is None
    reason = why_not(agent, 20, 6, "planner", [])
    assert reason == "trust 20 allows jobs up to size 5, this is size 6"


def test_agent_cannot_hire_itself():
    assert why_not(make_agent("Asha"), 20, 1, "Asha", []) == "is the one asking"


# ---- find_partners: who is shown, and in what order ------------------------


def test_agent_without_the_skill_is_ignored():
    agents = [make_agent("Writer", skill="write"), make_agent("Solver")]

    def trust_of(agent_id, skill):
        return 20

    found = find_partners(agents, trust_of, "planner", "solve", 1)
    assert get_names(found["shortlist"]) == ["Solver"]
    assert found["passed_over"] == []


def test_highest_trust_comes_first():
    found = search({"Low": 12, "High": 40, "Middle": 20}, size=3)
    assert get_names(found["shortlist"]) == ["High", "Middle", "Low"]


def test_newcomers_come_first_on_size_1_jobs():
    found = search({"Trusted": 40, "Newbie": 0}, size=1)
    assert get_names(found["shortlist"]) == ["Newbie", "Trusted"]
    assert "newcomer" in found["shortlist"][0]["reason"]


def test_newcomers_do_not_get_bigger_jobs():
    found = search({"Trusted": 40, "Newbie": 0}, size=2)
    assert get_names(found["shortlist"]) == ["Trusted"]
    assert get_names(found["passed_over"]) == ["Newbie"]


def test_only_the_top_3_are_shown():
    found = search({"A": 50, "B": 40, "C": 30, "D": 20}, size=2)
    assert get_names(found["shortlist"]) == ["A", "B", "C"]
    assert get_names(found["passed_over"]) == ["D"]
    assert found["passed_over"][0]["reason"] == "suitable, but 3 others ranked higher"


# ---- /discover over HTTP ---------------------------------------------------


def start_network():
    return TestClient(create_app(Registry()))


def join(client, name, skill, permissions):
    """Add one agent over HTTP and return its keys."""
    agent = Keys()
    owner = Keys(prefix="owner")
    profile = sign_profile(owner, agent.id, name, [skill], permissions)
    answer = client.post("/agents", json=sign_message(agent, "register", profile))
    assert answer.status_code == 200
    return agent


def discover(client, agent, body):
    return client.post("/discover", json=sign_message(agent, "discover", body))


def test_discover_works_and_writes_to_the_diary():
    client = start_network()
    planner = join(client, "Planner", "plan", ["hire"])
    solver = join(client, "Solver", "solve", ["work"])

    answer = discover(client, planner, {"skill": "solve", "size": 1})
    assert answer.status_code == 200
    found = answer.json()
    assert len(found["shortlist"]) == 1
    assert found["shortlist"][0]["agent_id"] == solver.id

    diary = client.get("/log").json()
    assert len(diary) == 1
    assert diary[0]["agent_id"] == planner.id
    assert diary[0]["action"] == "discover"
    assert diary[0]["details"] == {"skill": "solve", "size": 1, "found": found}


def test_discover_leaves_out_owners_to_avoid():
    client = start_network()
    planner = join(client, "Planner", "plan", ["hire"])
    solver = join(client, "Solver", "solve", ["work"])
    owner_id = client.get(f"/agents/{solver.id}").json()["owner_id"]

    body = {"skill": "solve", "size": 1, "avoid_owners": [owner_id]}
    found = discover(client, planner, body).json()
    assert found["shortlist"] == []
    assert "same owner" in found["passed_over"][0]["reason"]


def test_discover_is_refused_without_hire_permission():
    client = start_network()
    solver = join(client, "Solver", "solve", ["work"])
    answer = discover(client, solver, {"skill": "solve", "size": 1})
    assert answer.status_code == 403
    assert "'hire' permission" in answer.json()["refused"]


def test_discover_refuses_bad_requests():
    client = start_network()
    planner = join(client, "Planner", "plan", ["hire"])
    bad_requests = [
        ("just text", "a search needs a skill and a size"),
        ({"size": 1}, "skill must be a word"),
        ({"skill": "", "size": 1}, "skill must be a word"),
        ({"skill": "solve"}, "size must be a whole number from 1 to 100"),
        ({"skill": "solve", "size": 0}, "size must be a whole number from 1 to 100"),
        ({"skill": "solve", "size": 101}, "size must be a whole number from 1 to 100"),
        ({"skill": "solve", "size": 1.5}, "size must be a whole number from 1 to 100"),
        ({"skill": "solve", "size": True}, "size must be a whole number from 1 to 100"),
        (
            {"skill": "solve", "size": 1, "avoid_owners": "owner_a"},
            "avoid_owners must be a list",
        ),
    ]
    for body, reason in bad_requests:
        answer = discover(client, planner, body)
        assert answer.status_code == 403
        assert answer.json() == {"refused": reason}
