"""Who is on the network, who owns them and what they may do.

Joining needs two signatures:
  - the owner signs the profile, so an agent can't invent its own permissions
  - the agent signs the request, so an owner can't enrol a key they don't hold
"""

import json
import sqlite3
import time

from network.identity import IdentityError, Impersonation, check_message, make_id
from network.profile import NotAllowed, check_profile, name_shape, sign_profile

MESSAGE_LIFETIME = 60  # seconds a signed message stays valid

TABLES = """
CREATE TABLE IF NOT EXISTS agents (
    agent_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    skills TEXT NOT NULL,
    permissions TEXT NOT NULL,
    version INTEGER NOT NULL,
    looks_like TEXT
);
CREATE TABLE IF NOT EXISTS suspensions (
    agent_id TEXT PRIMARY KEY, reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS used_nonces (
    agent_id TEXT, nonce TEXT, expires INTEGER,
    PRIMARY KEY (agent_id, nonce)
);
CREATE TABLE IF NOT EXISTS verified_customers (agent_id TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS paused (agent_id TEXT PRIMARY KEY);
"""

# If the agent is already there, update it but keep its owner.
SAVE_AGENT = """
INSERT INTO agents
    (agent_id, name, owner_id, skills, permissions, version, looks_like)
VALUES (?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (agent_id) DO UPDATE SET
    name = excluded.name,
    skills = excluded.skills,
    permissions = excluded.permissions,
    version = excluded.version,
    looks_like = excluded.looks_like
"""


class Registry:
    def __init__(self, path=":memory:", clock=time.time):
        self.clock = clock
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(TABLES)

    # ---- checking messages -------------------------------------------------

    def authenticate(self, message, action, permission=None):
        """Return the sender's profile, or raise if the request must be refused."""
        self._check_sender(message, action)
        agent = self.get(message["agent_id"])
        if agent is None:
            raise NotAllowed("agent is not registered")
        if permission and permission not in agent["permissions"]:
            raise NotAllowed(f"{agent['name']} does not have the '{permission}' permission")
        return agent

    def _check_sender(self, message, action):
        """Check signature, suspension, action, age and one-time number, in that order."""
        self._check_signature(message)

        reason = self._suspension(message["agent_id"])
        if reason:
            raise NotAllowed(f"agent is suspended: {reason}")

        if message["action"] != action:
            raise IdentityError("this message was signed for a different action")

        now = int(self.clock())
        if abs(now - message["sent_at"]) > MESSAGE_LIFETIME:
            raise IdentityError("message is too old, or from the future")

        self._use_nonce(message, now)

    def _check_signature(self, message):
        try:
            check_message(message)
        except Impersonation as attack:
            # The signature proves who did this, so it is safe to punish them.
            self.suspend(attack.signer_id, f"tried to impersonate {attack.claimed_id}")
            raise

    def _use_nonce(self, message, now):
        """Remember the one-time number, or refuse if we have seen it before."""
        expires = message["sent_at"] + MESSAGE_LIFETIME
        with self.db:  # saves everything inside, or nothing if there is an error
            self.db.execute("DELETE FROM used_nonces WHERE expires < ?", (now,))
            try:
                self.db.execute(
                    "INSERT INTO used_nonces VALUES (?, ?, ?)",
                    (message["agent_id"], message["nonce"], expires),
                )
            except sqlite3.IntegrityError:
                raise IdentityError("message was already used") from None

    # ---- joining -----------------------------------------------------------

    def register(self, message):
        """Add an agent, or update it with a newer profile from the same owner."""
        self._check_sender(message, "register")
        profile = check_profile(message["body"], message["agent_id"])
        owner_id = make_id(profile["owner_public_key"], "owner")

        current = self.get(profile["agent_id"])
        if current:
            if current["owner_id"] != owner_id:
                raise NotAllowed("this agent belongs to another owner")
            if profile["version"] <= current["version"]:
                raise NotAllowed("a newer profile is already registered")

        values = (
            profile["agent_id"],
            profile["name"],
            owner_id,
            json.dumps(profile["skills"]),
            json.dumps(profile["permissions"]),
            profile["version"],
            self._find_lookalike(profile),
        )
        with self.db:
            self.db.execute(SAVE_AGENT, values)
        return self.get(profile["agent_id"])

    def _find_lookalike(self, profile):
        """ID of an earlier agent whose name looks the same, if there is one."""
        shape = name_shape(profile["name"])
        for other in self.db.execute("SELECT agent_id, name FROM agents ORDER BY rowid"):
            if other["agent_id"] == profile["agent_id"]:
                return None  # only agents that joined earlier count
            if name_shape(other["name"]) == shape:
                return other["agent_id"]
        return None

    # ---- looking up and suspending -----------------------------------------

    def get(self, agent_id):
        """One agent, or None."""
        rows = self.db.execute("SELECT * FROM agents WHERE agent_id = ?", (agent_id,))
        row = rows.fetchone()
        if row is None:
            return None
        return self._to_agent(row)

    def all(self):
        """Every agent, in the order they joined."""
        agents = []
        for row in self.db.execute("SELECT * FROM agents ORDER BY rowid"):
            agents.append(self._to_agent(row))
        return agents

    def suspend(self, agent_id, reason):
        """Shut an agent out. The first reason is kept."""
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO suspensions VALUES (?, ?)", (agent_id, reason)
            )

    def set_paused(self, agent_id, paused):
        """A pause is a human's choice, not a punishment. It can be taken back."""
        with self.db:
            self.db.execute("DELETE FROM paused WHERE agent_id = ?", (agent_id,))
            if paused:
                self.db.execute("INSERT INTO paused VALUES (?)", (agent_id,))

    def _is_paused(self, agent_id):
        rows = self.db.execute("SELECT * FROM paused WHERE agent_id = ?", (agent_id,))
        return rows.fetchone() is not None

    def _suspension(self, agent_id):
        """Why this ID is suspended, or None. Works for IDs that never joined."""
        rows = self.db.execute(
            "SELECT reason FROM suspensions WHERE agent_id = ?", (agent_id,)
        )
        row = rows.fetchone()
        if row is None:
            return None
        return row["reason"]

    def _to_agent(self, row):
        agent = dict(row)
        agent["suspended_because"] = self._suspension(agent["agent_id"])
        agent["paused"] = self._is_paused(agent["agent_id"])
        agent["skills"] = json.loads(agent["skills"])
        agent["permissions"] = json.loads(agent["permissions"])
        return agent
