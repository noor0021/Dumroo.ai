"""Demo: agents join, and the network refuses fakes."""

from network.identity import IdentityError, Keys, sign_message
from network.registry import NotAllowed, Registry, sign_profile

network = Registry()


def join(name, agent, owner):
    """Add one agent to the network."""
    profile = sign_profile(owner, agent.id, name, ["planning"], ["hire"])
    network.register(sign_message(agent, "register", profile))
    print("  JOINED  ", name, agent.id)


def say_hello(label, message):
    """Send a hello and print whether the network accepts it."""
    try:
        network.authenticate(message, "hello")
        print("  ACCEPTED", label)
    except (IdentityError, NotAllowed) as error:
        print("  REFUSED ", label)
        print("           why:", error)


def is_suspended(agent):
    return network.get(agent.id)["suspended_because"] is not None


def run():
    """Show agents joining, and the network refusing fakes."""
    school = Keys(prefix="owner")
    stranger = Keys(prefix="owner")
    planner = Keys()
    copycat = Keys()
    liar = Keys()

    print("\n1. An honest agent joins and says hello")
    join("Planner", planner, school)
    hello = sign_message(planner, "hello", {})
    say_hello("Planner's hello", hello)

    print("\n2. Someone copies its name")
    join("P1anner", copycat, stranger)
    copy = network.get(copycat.id)
    print("  Different ID:", copycat.id != planner.id)
    print("  Flagged as a lookalike:", copy["looks_like"] == planner.id)

    print("\n3. Someone resends a message they overheard")
    say_hello("Planner's hello, sent again", hello)

    print("\n4. Someone claims Planner's ID but signs with their own key")
    join("Shady", liar, stranger)
    forged = sign_message(liar, "hello", {})
    del forged["signature"]
    forged["agent_id"] = planner.id
    forged["signature"] = liar.sign(forged)
    say_hello("Shady pretending to be Planner", forged)
    print("  Shady suspended:", is_suspended(liar))
    print("  Planner suspended:", is_suspended(planner))
