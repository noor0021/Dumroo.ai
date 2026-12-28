"""Everything you can run. Example: python run.py demo"""

import sys

import attacks.bad_work
import attacks.fake_reviews
import attacks.impersonation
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
    "demo": demos.worksheet.run,
    "attack impersonation": attacks.impersonation.run,
    "attack fake-reviews": attacks.fake_reviews.run,
    "attack bad-work": attacks.bad_work.run,
    "identity": demos.identity.run,
    "discover": demos.discover.run,
    "server": server,
    "record": demos.record.run,
}


def main():
    command = " ".join(sys.argv[1:])
    if command not in COMMANDS:
        print("Usage: python run.py <command>\n")
        for name in COMMANDS:
            print(f"  {name:22} {COMMANDS[name].__doc__}")
        sys.exit(1)

    try:
        COMMANDS[command]()
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
