"""Human control: the diary, the stop button and the pause button."""

import json
import secrets
import time

from network.identity import IdentityError
from network.profile import NotAllowed


class NotNow(Exception):
    """A human stopped the network or paused this agent. It may try again later."""


class EventLog:
    """The network's diary: who did what, and why."""

    def __init__(self, db, clock=time.time, show=False):
        self.db = db
        self.clock = clock
        self.show = show  # True: also print each line on the screen
        self.db.execute(
            """
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY,
                at INTEGER,
                agent_id TEXT,
                action TEXT,
                details TEXT
            )
            """
        )

    def record(self, agent_id, action, details):
        """Write one line in the diary."""
        now = int(self.clock())
        self.db.execute(
            "INSERT INTO events (at, agent_id, action, details) VALUES (?, ?, ?, ?)",
            (now, agent_id, action, json.dumps(details)),
        )
        self.db.commit()
        if self.show and "text" in details:
            print("[Network]", details["text"], flush=True)

    def all(self):
        """Read the whole diary, oldest first."""
        events = []
        for row in self.db.execute("SELECT * FROM events ORDER BY id"):
            event = dict(row)
            event["details"] = json.loads(event["details"])
            events.append(event)
        return events


class Control:
    """The buttons. Only someone who knows the secret token can press them."""

    def __init__(self, registry, diary, token):
        self.registry = registry
        self.diary = diary
        self.token = token
        self.db = registry.db
        # One row here means the network is stopped, also after a restart
        self.db.execute("CREATE TABLE IF NOT EXISTS stopped (since INTEGER)")

    def press(self, body):
        """Do what the human asked: stop, start, pause or resume."""
        self.check_token(body)
        action = body.get("action")
        if action == "stop":
            self.stop()
        elif action == "start":
            self.start()
        elif action in ("pause", "resume"):
            self.set_paused(body.get("agent_id"), action == "pause")
        else:
            raise NotAllowed("action must be stop, start, pause or resume")
        return {"done": action, "stopped": self.is_stopped()}

    def check_token(self, body):
        given = body.get("token")
        if not isinstance(given, str):
            raise IdentityError("the control token is missing")
        # compare_digest always takes the same time, so nobody can guess it bit by bit
        same = secrets.compare_digest(given.encode(errors="replace"), self.token.encode())
        if not same:
            raise IdentityError("wrong control token")

    # ---- stop and start ----------------------------------------------------

    def is_stopped(self):
        return self.db.execute("SELECT * FROM stopped").fetchone() is not None

    def stop(self):
        if not self.is_stopped():
            self.db.execute("INSERT INTO stopped VALUES (?)", (int(time.time()),))
            self.db.commit()
        self.diary.record("human", "stop", {"text": "a human STOPPED the network"})

    def start(self):
        self.db.execute("DELETE FROM stopped")
        self.db.commit()
        self.diary.record("human", "start", {"text": "a human started the network again"})

    def set_paused(self, agent_id, paused):
        agent = None
        if isinstance(agent_id, str):
            agent = self.registry.get(agent_id)
        if agent is None:
            raise NotAllowed("no such agent")
        self.registry.set_paused(agent_id, paused)
        action = "resume"
        if paused:
            action = "pause"
        text = f"a human pressed {action} for {agent['name']}"
        self.diary.record("human", action, {"text": text})

    # ---- checked before every action ---------------------------------------

    def check_not_stopped(self):
        if self.is_stopped():
            raise NotNow("a human stopped the network")

    def check_not_paused(self, agent):
        if agent["paused"]:
            raise NotNow("a human paused this agent")
