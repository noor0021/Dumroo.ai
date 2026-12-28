"""Everything you can run. Example: python run.py demo"""

import sys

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
    "identity": demos.identity.run,
    "discover": demos.discover.run,
    "server": server,
    "record": demos.record.run,
}


def main():
    if len(sys.argv) == 2 and sys.argv[1] in COMMANDS:
        try:
            COMMANDS[sys.argv[1]]()
        except KeyboardInterrupt:
            print("Stopped.")
        return

    print("Usage: python run.py <command>\n")
    for name in COMMANDS:
        print(f"  {name:10} {COMMANDS[name].__doc__}")
    sys.exit(1)


if __name__ == "__main__":
    main()
