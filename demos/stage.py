"""Starts the network and the agents as separate programs, and always closes them."""

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

import llm
from agents.client import Connection
from network.customers import mark_verified
from network.identity import Keys
from network.receipts import Receipts
from network.registry import Registry, sign_profile

ROOT = Path(__file__).parent.parent
KEYS_FOLDER = ROOT / "keys"  # never in git


class Stage:
    """A temporary network. Call close() at the end, even after an error."""

    def __init__(self, port=8000):
        self.port = port
        self.url = f"http://127.0.0.1:{port}"
        self.programs = []
        if port_is_busy(port):
            sys.exit(f"Port {port} is busy. Close the other network first.")
        self.folder = Path(tempfile.mkdtemp(prefix="receipts-"))
        self.registry = Registry(str(self.folder / "network.db"))
        network_keys = Keys.load_or_create(KEYS_FOLDER / "network.key", "network")
        self.receipts = Receipts(self.registry.db, network_keys)
        signal.signal(signal.SIGTERM, stop_nicely)  # so close() also runs after a kill

    # ---- before the start: things only this computer may do ------------------

    def add_agent(self, name, skills, permissions, owner, past_jobs=0, size=8):
        """Make a key and an owner-signed profile. Returns the agent's folder.

        past_jobs gives it that many made-up receipts for passed jobs of this size.
        """
        folder = self.folder / name.replace(" ", "-")
        keys = Keys.load_or_create(folder / "agent.key")
        profile = sign_profile(owner, keys.id, name, skills, permissions)
        (folder / "profile.json").write_text(json.dumps(profile))
        if past_jobs > 0:
            for skill in skills:
                self.receipts.add_made_up_history(keys.id, skill, past_jobs, size)
            print(f"  MADE-UP HISTORY for this demo: {name}, {past_jobs} past jobs of size {size}")
        return folder

    def add_verified_school(self, name, owner):
        """A customer that a person has checked. Returns its connection."""
        folder = self.add_agent(name, [], ["hire"], owner)
        school = Connection(folder, self.url)
        mark_verified(self.registry.db, school.keys.id)
        return school

    # ---- programs ----------------------------------------------------------

    def start_program(self, module, *arguments):
        """Run one Python program next to this one."""
        environment = dict(os.environ)
        environment["LLM_CALLS_FILE"] = str(self.folder / "calls.txt")
        environment["LLM_SAVE_TO"] = str(self.folder / "recorded.json")
        command = [sys.executable, "-u", "-m", module]
        for argument in arguments:
            command.append(str(argument))
        # A new session: Ctrl-C reaches only this program, which then closes the others
        program = subprocess.Popen(
            command, cwd=ROOT, env=environment, start_new_session=True
        )
        self.programs.append(program)
        return program

    def start_everything(self, school, programs):
        """Start the network, then every agent, and wait until all have joined."""
        print(llm.describe_mode())
        self.start_network()
        for module, folder in programs:
            self.start_program(module, folder, self.url)
        school.join()
        self.wait_for_agents(len(programs) + 1)
        print(f"\n{len(programs)} agent programs are running, each with its own key.\n")

    def start_network(self, show_diary=True):
        mode = "quiet"
        if show_diary:
            mode = "show"
        network = self.start_program(
            "network.start", self.folder / "network.db", self.port, KEYS_FOLDER, mode
        )
        give_up_at = time.time() + 20
        while time.time() < give_up_at:
            if network.poll() is not None:
                break
            if port_is_busy(self.port):
                return
            time.sleep(0.05)
        raise RuntimeError("the network did not start")

    def wait_for_agents(self, count):
        """Wait until this many agents have joined."""
        give_up_at = time.time() + 30
        while time.time() < give_up_at:
            if len(httpx.get(self.url + "/agents").json()) >= count:
                return
            time.sleep(0.05)
        raise RuntimeError("not every agent joined")

    def read_state(self):
        """Ask the running network for its public state."""
        return httpx.get(self.url + "/state", timeout=10).json()

    def save_last_state(self):
        """The dashboard sets RECEIPTS_LAST_STATE, to show the end after we close."""
        path = os.environ.get("RECEIPTS_LAST_STATE")
        if path is None:
            return
        try:
            Path(path).write_text(json.dumps(self.read_state()))
        except httpx.HTTPError:
            pass  # the network never started, so there is no state to save

    def close(self):
        """Stop the agents first and the network last, then delete the folder."""
        self.save_last_state()
        for program in reversed(self.programs):
            program.terminate()
        for program in self.programs:
            try:
                program.wait(timeout=5)
            except subprocess.TimeoutExpired:
                program.kill()
                program.wait()
        self.registry.db.close()
        shutil.rmtree(self.folder, ignore_errors=True)
        print(f"\nClosed all {len(self.programs)} programs.")


def port_is_busy(port):
    """True if some program already answers on this port."""
    with socket.socket() as connection:
        connection.settimeout(1)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def stop_nicely(number, frame):
    sys.exit("Stopped.")


# ---- showing trust ---------------------------------------------------------


def find_agent(state, name):
    for agent in state["agents"]:
        if agent["name"] == name:
            return agent
    raise ValueError(f"no agent called {name}")


def print_trust(before, after):
    """Show how trust and score changed. Both are states read from the network."""
    print("\n---- Trust, counted from signed receipts ----")
    for old in before["agents"]:
        new = find_agent(after, old["name"])
        for number in range(len(old["skills"])):
            was, now = old["skills"][number], new["skills"][number]
            print(
                f"  {old['name']:12} {was['skill']:16}"
                f" trust {was['trust']:g} -> {now['trust']:g},"
                f" score {was['score']} -> {now['score']}, {new['status']}"
            )
