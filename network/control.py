"""The network's diary: who did what, and why."""

import json
import time


class EventLog:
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
