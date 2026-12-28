"""Shared parts of every attack: send, show the answer, and give an honest verdict."""

from agents.client import Refused
from demos.stage import find_agent


def was_refused(label, connection, path, action, body):
    """Send a signed request and print the answer. True if the network said no."""
    try:
        connection.send(path, action, body)
    except Refused as problem:
        print(f"  REFUSED   {label}")
        print(f"            why: {problem}")
        return True
    print(f"  ACCEPTED  {label}")
    return False


def print_before_and_after(before, after, name):
    """Trust, score and status of one agent, read from the network both times."""
    old = find_agent(before, name)
    new = find_agent(after, name)
    for number in range(len(old["skills"])):
        was, now = old["skills"][number], new["skills"][number]
        print(
            f"  {name}: trust {was['trust']:g} -> {now['trust']:g},"
            f" score {was['score']} -> {now['score']},"
            f" {old['status']} -> {new['status']}"
        )


def get_trust(state, name):
    """Trust in the first skill of this agent."""
    return find_agent(state, name)["skills"][0]["trust"]


def give_verdict(checks):
    """checks is a list of (what must be true, is it true). One NO means it got through."""
    print("\nDid the network hold?")
    survived = True
    for text, is_true in checks:
        if is_true:
            print("  yes  " + text)
        else:
            print("  NO   " + text)
            survived = False

    if survived:
        print("\nRESULT: SURVIVED")
    else:
        print("\nRESULT: GOT THROUGH")
    return survived
