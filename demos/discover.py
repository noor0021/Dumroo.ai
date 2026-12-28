"""Demo: a Planner finds its own partners, with a reason for every choice."""

from network.discovery import find_partners
from network.identity import Keys, sign_message
from network.registry import Registry, sign_profile

network = Registry()
points = {}  # made-up trust for this demo; step 4 makes agents earn it


def trust_of(agent_id, skill):
    return points[agent_id]


def join(name, skill, trust, owner):
    """Add one agent to the network."""
    agent = Keys()
    profile = sign_profile(owner, agent.id, name, [skill], ["work"])
    network.register(sign_message(agent, "register", profile))
    points[agent.id] = trust
    return agent.id


def search(skill, size, avoid_owners):
    """Search, print every decision and return the agent in first place."""
    print(f"\nPlanner needs: {skill}, size {size}")
    found = find_partners(network.all(), trust_of, "planner", skill, size, avoid_owners)
    for agent in found["shortlist"]:
        print("  YES", agent["name"], "-", agent["reason"])
    for agent in found["passed_over"]:
        print("  NO ", agent["name"], "-", agent["reason"])

    best = found["shortlist"][0]
    print("  Planner picks:", best["name"])
    return network.get(best["agent_id"])


def run():
    """Show a Planner finding its own partners."""
    school_a = Keys(prefix="owner")
    school_b = Keys(prefix="owner")

    join("Asha", "write-questions", 20, school_a)
    join("Bilal", "write-questions", 12, school_b)
    join("Asha Solver", "solve-fractions", 40, school_a)
    join("Chitra", "solve-fractions", 16, school_b)
    join("Dev", "solve-fractions", 9, school_b)
    join("Newbie", "solve-fractions", 0, school_b)
    shady = join("Shady", "solve-fractions", 30, school_b)
    network.suspend(shady, "caught cheating")

    writer = search("write-questions", 3, [])
    print("\nThe Solver checks the Writer, so it must have a different owner.")
    search("solve-fractions", 3, [writer["owner_id"]])
    print("\nA tiny job gives newcomers a chance.")
    search("solve-fractions", 1, [])
