"""Who is on the network, who owns them and what they may do.

Joining needs two signatures:
  - the owner signs the profile, so an agent can't invent its own permissions
  - the agent signs the request, so an owner can't enrol a key they don't hold
"""

import json
import re
import sqlite3
import time
import unicodedata

from network.identity import (
    IdentityError,
    Impersonation,
    check_message,
    make_id,
    signature_ok,
)

PERMISSIONS = {"hire", "work"}
MESSAGE_LIFETIME = 60  # seconds a signed message stays valid

PROFILE_FIELDS = {
    "agent_id",
    "name",
    "owner_public_key",
    "skills",
    "permissions",
    "version",
}

# Characters often swapped in to fake a name: digits and "i", then Cyrillic letters.
LOOKALIKES = str.maketrans("0135i" + "аеорсхі", "olesl" + "aeopcxl")


class NotAllowed(Exception):
    """We know who is asking, but the answer is no. The text says why."""


def name_shape(name):
    """Reduce a name to its basic shape, so "P1anner" and "planner" match."""
    plain = unicodedata.normalize("NFKC", name).casefold().translate(LOOKALIKES)
    return re.sub(r"[\W_]", "", plain)


def sign_profile(owner_keys, agent_id, name, skills, permissions, version=1):
    """Done by the owner: describe an agent and sign the description."""
    profile = {
        "agent_id": agent_id,
        "name": name,
        "owner_public_key": owner_keys.public_key,
        "skills": sorted(skills),
        "permissions": sorted(permissions),
        "version": version,
    }
    return {"profile": profile, "owner_signature": owner_keys.sign(profile)}


class Registry:
    def __init__(self, path=":memory:", clock=time.time):
        self.clock = clock
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(
            """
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
            """
        )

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
        """Signature, suspension, purpose, age, then one-time number."""
        try:
            check_message(message)
        except Impersonation as attack:
            # The signature proves who did this, so it is safe to punish them.
            self.suspend(attack.signer_id, f"tried to impersonate {attack.claimed_id}")
            raise

        reason = self._suspension(message["agent_id"])
        if reason:
            raise NotAllowed(f"agent is suspended: {reason}")
        if message["action"] != action:
            raise IdentityError("this message was signed for a different action")

        now = int(self.clock())
        if abs(now - message["sent_at"]) > MESSAGE_LIFETIME:
            raise IdentityError("message is too old, or from the future")

        with self.db:
            self.db.execute("DELETE FROM used_nonces WHERE expires < ?", (now,))
            try:
                self.db.execute(
                    "INSERT INTO used_nonces VALUES (?, ?, ?)",
                    (
                        message["agent_id"],
                        message["nonce"],
                        message["sent_at"] + MESSAGE_LIFETIME,
                    ),
                )
            except sqlite3.IntegrityError:
                raise IdentityError("message was already used") from None

    # ---- joining and profiles ----------------------------------------------

    def register(self, message):
        """Add an agent, or update it with a newer profile from the same owner."""
        self._check_sender(message, "register")
        profile = self._check_profile(message["body"], message["agent_id"])
        owner_id = make_id(profile["owner_public_key"], "owner")
        current = self.get(profile["agent_id"])
        if current:
            if current["owner_id"] != owner_id:
                raise NotAllowed("this agent belongs to another owner")
            if profile["version"] <= current["version"]:
                raise NotAllowed("a newer profile is already registered")

        with self.db:
            self.db.execute(
                """
                INSERT INTO agents
                    (agent_id, name, owner_id, skills, permissions, version, looks_like)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (agent_id) DO UPDATE SET
                    name = excluded.name,
                    skills = excluded.skills,
                    permissions = excluded.permissions,
                    version = excluded.version,
                    looks_like = excluded.looks_like
                """,
                (
                    profile["agent_id"],
                    profile["name"],
                    owner_id,
                    json.dumps(profile["skills"]),
                    json.dumps(profile["permissions"]),
                    profile["version"],
                    self._find_lookalike(profile),
                ),
            )
        return self.get(profile["agent_id"])

    def _check_profile(self, body, sender_id):
        """Return the profile if it is well formed and the owner signed it."""
        if not isinstance(body, dict) or set(body) != {"profile", "owner_signature"}:
            raise IdentityError("registration needs a profile and the owner's signature")
        profile = body["profile"]
        if not isinstance(profile, dict) or set(profile) != PROFILE_FIELDS:
            raise IdentityError("profile has missing or extra fields")
        if not signature_ok(profile, body["owner_signature"], profile["owner_public_key"]):
            raise IdentityError("the owner did not sign this profile")
        if profile["agent_id"] != sender_id:
            raise IdentityError("this profile was signed for a different agent")

        name, version = profile["name"], profile["version"]
        if not isinstance(name, str) or not 1 <= len(name) <= 40 or not name_shape(name):
            raise NotAllowed("name must be 1 to 40 characters, with a letter or number")
        if type(version) is not int or not 1 <= version <= 1_000_000:
            raise NotAllowed("version must be a whole number from 1")
        for field in ("skills", "permissions"):
            values = profile[field]
            if not isinstance(values, list) or not all(
                isinstance(value, str) for value in values
            ):
                raise NotAllowed(f"{field} must be a list of words")
        unknown = set(profile["permissions"]) - PERMISSIONS
        if unknown:
            raise NotAllowed(f"unknown permissions: {', '.join(sorted(unknown))}")
        return profile

    def _find_lookalike(self, profile):
        """ID of an earlier agent whose name looks the same, if there is one."""
        for other in self.db.execute("SELECT agent_id, name FROM agents ORDER BY rowid"):
            if other["agent_id"] == profile["agent_id"]:
                return None  # only agents that joined earlier count
            if name_shape(other["name"]) == name_shape(profile["name"]):
                return other["agent_id"]
        return None

    # ---- looking up and suspending -----------------------------------------

    def get(self, agent_id):
        row = self.db.execute(
            "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)
        ).fetchone()
        return self._to_agent(row) if row else None

    def all(self):
        rows = self.db.execute("SELECT * FROM agents ORDER BY rowid")
        return [self._to_agent(row) for row in rows]

    def suspend(self, agent_id, reason):
        with self.db:
            self.db.execute(
                "INSERT OR IGNORE INTO suspensions VALUES (?, ?)", (agent_id, reason)
            )

    def _suspension(self, agent_id):
        """Why this ID is suspended, or None. Works for IDs that never joined."""
        row = self.db.execute(
            "SELECT reason FROM suspensions WHERE agent_id = ?", (agent_id,)
        ).fetchone()
        return row["reason"] if row else None

    def _to_agent(self, row):
        agent = dict(row)
        agent["suspended_because"] = self._suspension(agent["agent_id"])
        agent["skills"] = json.loads(agent["skills"])
        agent["permissions"] = json.loads(agent["permissions"])
        return agent
