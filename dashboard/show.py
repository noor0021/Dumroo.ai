"""Runs one demo or attack as its own program and remembers what it printed."""

import json
import os
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import httpx

ROOT = Path(__file__).parent.parent
NETWORK = "http://127.0.0.1:8000"
SECONDS_PER_JOB = "2.5"  # slow enough for a person to follow, and to press stop

COMMANDS = {
    "demo": ["demo"],
    "impersonation": ["attack", "impersonation"],
    "fake-reviews": ["attack", "fake-reviews"],
    "bad-work": ["attack", "bad-work"],
    "ring": ["attack", "ring"],
    "sleeper": ["attack", "sleeper"],
}


class Show:
    """At most one demo or attack runs at a time."""

    def __init__(self):
        self.name = None
        self.number = 0  # goes up with every start, so the page knows it is a new run
        self.program = None
        self.lines = []
        self.state = None
        self.state_file = Path(tempfile.mkdtemp(prefix="dashboard-")) / "last_state.json"

    def start(self, name):
        """Close the old run, if any, and start a new one."""
        self.close()
        self.name = name
        self.number += 1
        self.lines = []
        self.state = None
        self.state_file.unlink(missing_ok=True)

        environment = dict(os.environ)
        environment["RECEIPTS_DELAY"] = SECONDS_PER_JOB
        environment["RECEIPTS_LAST_STATE"] = str(self.state_file)
        self.program = subprocess.Popen(
            [sys.executable, "-u", "run.py"] + COMMANDS[name],
            cwd=ROOT,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            start_new_session=True,
        )
        reader = threading.Thread(
            target=self.read_lines, args=(self.program, self.lines), daemon=True
        )
        reader.start()

    def read_lines(self, program, lines):
        for line in program.stdout:
            lines.append(line.rstrip())

    def is_running(self):
        return self.program is not None and self.program.poll() is None

    def close(self):
        """Ask the running demo to close its programs, and wait until it has."""
        if self.is_running():
            self.program.terminate()
            self.program.wait(timeout=30)

    def read_state(self):
        """The network's state now. After the run, the last state it had."""
        if self.is_running():
            try:
                self.state = httpx.get(NETWORK + "/state", timeout=5).json()
            except httpx.HTTPError:
                pass  # the network is just starting or closing, so keep the old state
        elif self.state_file.exists():
            self.state = json.loads(self.state_file.read_text())
        return self.state
