"""Everything you can run, in one place. Try: python run.py identity"""

import sys

from network.identity import IdentityError, Keys, sign_message
from network.registry import NotAllowed, Registry, sign_profile


def attempt(label, action):
    """Run one step and print whether the network accepted or refused it."""
    try:
        action()
        print(f"  ACCEPTED  {label}")
    except (IdentityError, NotAllowed) as error:
        print(f"  REFUSED   {label}\n            why: {error}")


def identity():
    """Show agents joining, and the network refusing fakes."""
    network = Registry()
    school, stranger = Keys(prefix="owner"), Keys(prefix="owner")
    planner, copycat, liar = Keys(), Keys(), Keys()

    def join(owner, agent, name):
        profile = sign_profile(owner, agent.id, name, ["planning"], ["hire"])
        network.register(sign_message(agent, "register", profile))

    print("\n1. An honest agent joins")
    attempt("Planner joins with its owner's signature", lambda: join(school, planner, "Planner"))
    hello = sign_message(planner, "hello", {})
    attempt("Planner says hello, signed with its key", lambda: network.authenticate(hello, "hello"))

    print("\n2. Someone copies its name")
    attempt("P1anner joins", lambda: join(stranger, copycat, "P1anner"))
    print(f"            real: {planner.id}")
    print(f"            copy: {copycat.id}")
    print(f"            flagged as a lookalike: {network.get(copycat.id)['looks_like'] == planner.id}")

    print("\n3. Someone resends a message they overheard")
    attempt("Planner's hello, sent again", lambda: network.authenticate(hello, "hello"))

    print("\n4. Someone claims Planner's ID but signs with their own key")
    join(stranger, liar, "Shady")
    forged = sign_message(liar, "hello", {})
    del forged["signature"]
    forged["agent_id"] = planner.id
    forged["signature"] = liar.sign(forged)
    attempt("Shady pretends to be Planner", lambda: network.authenticate(forged, "hello"))
    print(f"            Shady suspended:   {bool(network.get(liar.id)['suspended_because'])}")
    print(f"            Planner suspended: {bool(network.get(planner.id)['suspended_because'])}\n")


def server():
    """Start the network at http://127.0.0.1:8000"""
    import uvicorn

    from network.server import create_app

    uvicorn.run(create_app(), host="127.0.0.1", port=8000)


COMMANDS = {"identity": identity, "server": server}

if __name__ == "__main__":
    command = COMMANDS.get(sys.argv[1]) if len(sys.argv) == 2 else None
    if command is None:
        print("Usage: python run.py <command>\n")
        for name, function in COMMANDS.items():
            print(f"  {name:10} {function.__doc__}")
        sys.exit(1)
    command()
