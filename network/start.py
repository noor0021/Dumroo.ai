"""Starts the network as its own program.

python -m network.start <database file> <port> <keys folder> <show or quiet>
"""

import secrets
import sys
from pathlib import Path

import uvicorn

from network.identity import Keys, write_secret
from network.registry import Registry
from network.server import create_app


def start(database, port, keys_folder, show_diary=True):
    network_keys = Keys.load_or_create(Path(keys_folder) / "network.key", "network")
    token = make_control_token(Path(keys_folder) / "control.token")
    app = create_app(Registry(database), network_keys, token, show_diary)
    uvicorn.run(app, host="127.0.0.1", port=port, log_level="warning")


def make_control_token(path):
    """A new secret for every start. Whoever can read this file can press the buttons."""
    path.unlink(missing_ok=True)
    token = secrets.token_hex(32)
    write_secret(path, token)
    return token


if __name__ == "__main__":
    start(sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4] == "show")
