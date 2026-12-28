"""Attack 2: 100 accounts with one owner praise each other's boss."""

from agents.client import Connection, Refused
from attacks.common import get_trust, give_verdict, print_before_and_after
from demos.stage import Stage
from network.identity import Keys
from network.jobs import SOLVE

FAKES = 100


def run(port=8000):
    """100 accounts of one owner post 5 stars without a receipt"""
    stage = Stage(port)
    try:
        attacker = Keys(prefix="owner")
        shady_folder = stage.add_agent("Shady", [SOLVE], ["work"], attacker, 5)
        folders = []
        for number in range(FAKES):
            folders.append(stage.add_agent(f"Fan {number}", ["cheering"], ["work"], attacker))
        stage.start_network(show_diary=False)

        shady = Connection(shady_folder, stage.url)
        shady.join()
        fans = []
        for folder in folders:
            fan = Connection(folder, stage.url)
            fan.join()
            fans.append(fan)
        before = stage.read_state()

        print(f"\n{FAKES} accounts with Shady's owner each post 5 stars, with no receipt")
        refused = 0
        for number in range(FAKES):
            body = {"about": shady.keys.id, "stars": 5, "text": "The best!"}
            try:
                fans[number].send("/reviews", "review", body)
            except Refused as problem:
                refused += 1
                if number < 3 or number == FAKES - 1:
                    print(f"  REFUSED   Fan {number}: {problem}")
        print(f"  {refused} of {FAKES} were refused")

        after = stage.read_state()
        suspended = 0
        for agent in after["agents"]:
            if agent["name"].startswith("Fan") and agent["status"] == "suspended":
                suspended += 1
        print(f"  {suspended} of {FAKES} fake accounts are suspended")
        print("\nTrust before and after")
        print_before_and_after(before, after, "Shady")

        return give_verdict(
            [
                ("every fake review was refused", refused == FAKES),
                ("no review was saved", after["reviews"] == []),
                ("every fake account is suspended", suspended == FAKES),
                (
                    "Shady's trust was cut in half",
                    get_trust(after, "Shady") == get_trust(before, "Shady") / 2,
                ),
            ]
        )
    finally:
        stage.close()
