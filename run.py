"""Everything you can run. Example: python run.py demo"""

import sys

import attacks.bad_work
import attacks.fake_reviews
import attacks.impersonation
import attacks.ring
import attacks.sleeper
import dashboard.app
import demos.control
import demos.discover
import demos.identity
import demos.record
import demos.worksheet
from network.start import start


def server():
    """Start the network at http://127.0.0.1:8000"""
    print("The network runs at http://127.0.0.1:8000 (Ctrl-C to close)")
    start("receipts.db", 8000, "keys")


COMMANDS = {
    "dashboard": dashboard.app.run,
    "demo": demos.worksheet.run,
    "demo slow": demos.worksheet.run_slowly,
    "attack impersonation": attacks.impersonation.run,
    "attack fake-reviews": attacks.fake_reviews.run,
    "attack bad-work": attacks.bad_work.run,
    "attack ring": attacks.ring.run,
    "attack sleeper": attacks.sleeper.run,
    "identity": demos.identity.run,
    "discover": demos.discover.run,
    "server": server,
    "record": demos.record.run,
}


def main():
    words = sys.argv[1:]
    if words in (["stop"], ["start"]):
        demos.control.press(words[0])
        return
    if len(words) >= 2 and words[0] in ("pause", "resume"):
        demos.control.press(words[0], " ".join(words[1:]))
        return

    command = " ".join(words)
    if command not in COMMANDS:
        print("Usage: python run.py <command>\n")
        for name in COMMANDS:
            print(f"  {name:22} {COMMANDS[name].__doc__}")
        print("\nWhile a network is running, from another terminal:")
        print("  stop | start | pause <agent> | resume <agent>")
        sys.exit(1)

    try:
        COMMANDS[command]()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
