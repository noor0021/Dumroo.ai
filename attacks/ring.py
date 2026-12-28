"""Attack 4: Shady and 100 fakes with different owners hire each other."""

from agents.client import Connection
from attacks.common import get_trust, give_verdict, print_before_and_after
from attacks.trading import check_worksheet, deliver, solve_honestly, write_worksheet
from demos.stage import Stage, find_agent
from network.identity import Keys
from network.jobs import PLAN, SOLVE, WRITE

FAKES = 100


def run(port=8000):
    """100 fakes with different owners trade real jobs with Shady"""
    stage = Stage(port)
    try:
        shady_folder = stage.add_agent("Shady", [SOLVE], ["work"], Keys(prefix="owner"), 5)
        folders = []
        for number in range(FAKES):
            name = f"Friend {number}"
            owner = Keys(prefix="owner")  # a new owner for every fake
            folders.append(stage.add_agent(name, [PLAN, WRITE], ["hire", "work"], owner))
        stage.start_network(show_diary=False)

        shady = Connection(shady_folder, stage.url)
        shady.join()
        friends = []
        for folder in folders:
            friend = Connection(folder, stage.url)
            friend.join()
            friends.append(friend)
        before = stage.read_state()

        print(f"\n{FAKES} times: one friend orders, one plans, one writes, Shady solves")
        for number in range(FAKES):
            customer = friends[number]
            planner = friends[(number + 1) % FAKES]
            writer = friends[(number + 2) % FAKES]
            play_round(customer, planner, writer, shady)

        after = stage.read_state()
        return report(before, after)
    finally:
        stage.close()


def play_round(customer, planner, writer, shady):
    """One real job from start to end, and then 5 stars for Shady with a real receipt."""
    plan_job, write_job = write_worksheet(customer, planner, writer, 1)
    solve_job = check_worksheet(planner, shady, write_job, solve_honestly)
    deliver(planner, plan_job, {"write_job": write_job["job_id"]})

    for receipt in planner.get("/receipts/" + solve_job["job_id"]):
        body = {"about": shady.keys.id, "stars": 5, "receipt_id": receipt["receipt_id"]}
        planner.send("/reviews", "review", body)


def report(before, after):
    """Print what the ring achieved, all read from the network."""
    passed = 0
    points = 0
    for receipt in after["receipts"]:
        if receipt["job"]:  # leaves out the made-up history
            points += receipt["points"]
            if receipt["result"] == "passed":
                passed += 1
    richest = 0
    for agent in after["agents"]:
        if agent["name"] != "Shady":
            for item in agent["skills"]:
                richest = max(richest, item["trust"])

    old_stars = find_agent(before, "Shady")["stars"]
    new_stars = find_agent(after, "Shady")["stars"]
    print(f"  {passed} jobs passed their check, and they paid {points} points in total")
    print(f"  {len(after['reviews'])} reviews with 5 stars were saved for people to read")
    print(f"  stars that break ties: {old_stars:g} -> {new_stars:g}")
    print("\nTrust before and after")
    print_before_and_after(before, after, "Shady")

    return give_verdict(
        [
            ("the ring really finished its jobs", passed == 3 * FAKES),
            (
                "Shady's trust did not change",
                get_trust(before, "Shady") == get_trust(after, "Shady"),
            ),
            ("no fake earned any trust", richest == 0),
            ("the 5-star reviews don't move Shady up", old_stars == new_stars),
        ]
    )
