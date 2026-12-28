"""Starts the network as its own program.

python -m network.start <database file> <port>
"""

import sys

import uvicorn

from network.registry import Registry
from network.server import create_app
from network.trust import read_made_up_trust


def start(database, port):
    registry = Registry(database)

    def trust_of(agent_id, skill):
        return read_made_up_trust(registry.db, agent_id, skill)

    app = create_app(registry, trust_of, show_diary=True)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    start(sys.argv[1], int(sys.argv[2]))
