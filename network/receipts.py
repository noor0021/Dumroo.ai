"""Receipts: signed proof of what happened to each checked job.

The network signs every receipt with its own key. If anyone changes a receipt in the
database, the signature no longer fits and the receipt is ignored.
"""

import json
import secrets
import time

from network.identity import signature_ok

TABLE = """
CREATE TABLE IF NOT EXISTS receipts (
    receipt_id TEXT PRIMARY KEY,
    agent TEXT NOT NULL,
    skill TEXT NOT NULL,
    data TEXT NOT NULL,
    signature TEXT NOT NULL
)
"""


class Receipts:
    def __init__(self, db, network_keys, clock=time.time):
        self.db = db
        self.keys = network_keys
        self.clock = clock
        self.already_checked = set()  # checking a signature is slow, so do it once
        self.db.execute(TABLE)

    def write(self, agent, skill, result, points=0, job=None, customer=None, verified=False):
        """Sign and save one receipt. job is None if it is not about a job."""
        receipt = {
            "receipt_id": "receipt_" + secrets.token_hex(8),
            "first_job": None,
            "job": None,
            "agent": agent,
            "skill": skill,
            "result": result,
            "points": points,
            "customer": customer,
            "verified_customer": verified,
            "time": int(self.clock()),
        }
        if job:
            receipt["first_job"] = job["first_job"]
            receipt["job"] = job["job_id"]

        self.db.execute(
            "INSERT INTO receipts VALUES (?, ?, ?, ?, ?)",
            (
                receipt["receipt_id"],
                agent,
                skill,
                json.dumps(receipt),
                self.keys.sign(receipt),
            ),
        )
        self.db.commit()
        return receipt

    def add_made_up_history(self, agent, skill, jobs, size):
        """For demos only: pretend this agent already passed some jobs.

        No web address calls this. The receipts say "made-up history" as customer.
        """
        for _ in range(jobs):
            self.write(agent, skill, "passed", size, customer="made-up history")

    # ---- reading -----------------------------------------------------------

    def read(self, row):
        """Turn a database row into a receipt, or None if anyone changed it."""
        try:
            receipt = json.loads(row["data"])
        except ValueError:
            return None
        # The set holds the exact text and signature, so a changed row is checked again
        proof = (row["data"], row["signature"])
        if proof not in self.already_checked:
            if not signature_ok(receipt, row["signature"], self.keys.public_key):
                return None
            self.already_checked.add(proof)
        # A real receipt copied to another row must not count a second time
        for name in ("receipt_id", "agent", "skill"):
            if receipt[name] != row[name]:
                return None
        return receipt

    def get(self, receipt_id):
        """One genuine receipt, or None."""
        if not isinstance(receipt_id, str):
            return None
        row = self.db.execute(
            "SELECT * FROM receipts WHERE receipt_id = ?", (receipt_id,)
        ).fetchone()
        if row is None:
            return None
        return self.read(row)

    def of_agent(self, agent, skill):
        """The genuine receipts of one agent for one skill, oldest first."""
        rows = self.db.execute(
            "SELECT * FROM receipts WHERE agent = ? AND skill = ? ORDER BY rowid",
            (agent, skill),
        )
        return self.keep_genuine(rows)

    def skills_of(self, agent):
        """Every skill this agent has a receipt for."""
        skills = []
        rows = self.db.execute("SELECT DISTINCT skill FROM receipts WHERE agent = ?", (agent,))
        for row in rows:
            skills.append(row["skill"])
        return skills

    def of_job(self, job_id):
        """The genuine receipts of one job. There is at most one."""
        found = []
        for receipt in self.all():
            if receipt["job"] == job_id:
                found.append(receipt)
        return found

    def all(self):
        """Every genuine receipt, oldest first."""
        return self.keep_genuine(self.db.execute("SELECT * FROM receipts ORDER BY rowid"))

    def keep_genuine(self, rows):
        receipts = []
        for row in rows:
            receipt = self.read(row)
            if receipt:
                receipts.append(receipt)
        return receipts
