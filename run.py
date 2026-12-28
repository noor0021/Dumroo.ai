"""Everything you can run. Example: python run.py identity"""

import sys

import demos.discover
import demos.identity


def server():
    """Start the network at http://127.0.0.1:8000"""
    import uvicorn

    from network.server import create_app

    uvicorn.run(create_app(), host="127.0.0.1", port=8000)


COMMANDS = {
    "identity": demos.identity.run,
    "discover": demos.discover.run,
    "server": server,
}


def main():
    if len(sys.argv) == 2 and sys.argv[1] in COMMANDS:
        COMMANDS[sys.argv[1]]()
        return

    print("Usage: python run.py <command>\n")
    for name in COMMANDS:
        print(f"  {name:10} {COMMANDS[name].__doc__}")
    sys.exit(1)


if __name__ == "__main__":
    main()
