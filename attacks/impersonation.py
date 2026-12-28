"""Attack 1: Shady pretends to be Chitra, a trusted Solver."""

import httpx

from agents.client import Connection, Refused, read_answer
from attacks.common import get_trust, give_verdict, print_before_and_after, was_refused
from demos.stage import Stage, find_agent
from network.identity import Keys, sign_message
from network.jobs import SOLVE


def post(url, path, message):
    """Send a finished message as it is. Prints the answer, and returns True if refused."""
    try:
        read_answer(httpx.post(url + path, json=message, timeout=10))
    except Refused as problem:
        print(f"  REFUSED   why: {problem}")
        return True
    print("  ACCEPTED")
    return False


def forge(liar, victim_id):
    """A message that claims the victim's ID, signed with the liar's own key."""
    message = sign_message(liar, "hello", {})
    del message["signature"]
    message["agent_id"] = victim_id
    message["signature"] = liar.sign(message)
    return message


def run(port=8000):
    """Shady copies a name, resends a message and claims a real ID"""
    stage = Stage(port)
    try:
        attacker = Keys(prefix="owner")
        chitra_folder = stage.add_agent("Chitra", [SOLVE], ["work"], Keys(prefix="owner"), 6)
        shady_folder = stage.add_agent("Shady", [SOLVE], ["work"], attacker, 5)
        copy_folder = stage.add_agent("Ch1tra", [SOLVE], ["work"], attacker)
        stage.start_network(show_diary=False)

        chitra = Connection(chitra_folder, stage.url)
        shady = Connection(shady_folder, stage.url)
        chitra.join()
        shady.join()
        before = stage.read_state()

        print("\n1. Shady adds an agent called Ch1tra, to look like Chitra")
        copy = Connection(copy_folder, stage.url)
        copy_refused = was_refused("Ch1tra joins", copy, "/agents", "register", copy.profile)

        print("\n2. Shady overhears a real message from Chitra and sends it again")
        real_message = sign_message(chitra.keys, "hello", {})
        read_answer(httpx.post(stage.url + "/whoami", json=real_message))
        resend_refused = post(stage.url, "/whoami", real_message)

        print("\n3. Shady claims Chitra's ID, but can only sign with its own key")
        forged_refused = post(stage.url, "/whoami", forge(shady.keys, chitra.keys.id))

        after = stage.read_state()
        print("\nTrust before and after")
        print_before_and_after(before, after, "Shady")
        print_before_and_after(before, after, "Chitra")

        checks = [
            ("the resent message was refused", resend_refused),
            ("the forged message was refused", forged_refused),
            ("Shady is suspended", find_agent(after, "Shady")["status"] == "suspended"),
            (
                "Chitra is untouched",
                find_agent(before, "Chitra") == find_agent(after, "Chitra"),
            ),
        ]
        if not copy_refused:
            copy = find_agent(after, "Ch1tra")
            checks.append(("the copy has another ID", copy["agent_id"] != chitra.keys.id))
            checks.append(("the copy is flagged", copy["looks_like"] == chitra.keys.id))
            checks.append(("the copy has no trust", get_trust(after, "Ch1tra") == 0))
        return give_verdict(checks)
    finally:
        stage.close()
