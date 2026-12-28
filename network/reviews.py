"""Reviews: opinions with proof. They never change trust, they only break ties."""

import time

from network.profile import NotAllowed

MAX_FAKE_TRIES = 3
NO_REVIEWS = 3  # an agent without reviews counts as average

TABLES = """
CREATE TABLE IF NOT EXISTS reviews (
    receipt_id TEXT, reviewer TEXT, about TEXT, stars INTEGER, text TEXT, time INTEGER,
    PRIMARY KEY (receipt_id, reviewer)
);
CREATE TABLE IF NOT EXISTS fake_tries (reviewer TEXT, about TEXT);
"""


class Reviews:
    def __init__(self, registry, jobs, receipts, reputation, diary, clock=time.time):
        self.registry = registry
        self.db = registry.db
        self.jobs = jobs
        self.receipts = receipts
        self.reputation = reputation
        self.diary = diary
        self.clock = clock
        self.db.executescript(TABLES)

    def add(self, reviewer, body):
        """Save a review, if a receipt proves that both agents did a job together."""
        about, stars, text = self.read_review(body)

        if not self.has_proof(reviewer, about, body.get("receipt_id")):
            self.note_fake_try(reviewer, about)
            raise NotAllowed("a review needs a receipt for a job you two did together")
        if reviewer["owner_id"] == about["owner_id"]:
            raise NotAllowed("an owner can't review its own agents")

        key = (body["receipt_id"], reviewer["agent_id"])
        old = self.db.execute(
            "SELECT * FROM reviews WHERE receipt_id = ? AND reviewer = ?", key
        ).fetchone()
        if old:
            raise NotAllowed("you already reviewed this job")

        self.db.execute(
            "INSERT INTO reviews VALUES (?, ?, ?, ?, ?, ?)",
            (*key, about["agent_id"], stars, text, int(self.clock())),
        )
        self.db.commit()
        line = f"{reviewer['name']} gave {about['name']} {stars} stars, with a receipt"
        self.diary.record(reviewer["agent_id"], "review", {"text": line})
        return {"saved": True}

    def read_review(self, body):
        if not isinstance(body, dict):
            raise NotAllowed("a review needs about, stars and receipt_id")
        about = None
        if isinstance(body.get("about"), str):
            about = self.registry.get(body["about"])
        if about is None:
            raise NotAllowed("no such agent to review")

        stars = body.get("stars")
        if type(stars) is not int or stars < 1 or stars > 5:
            raise NotAllowed("stars must be a whole number from 1 to 5")
        text = body.get("text", "")
        if not isinstance(text, str) or len(text) > 200:
            raise NotAllowed("the text must have at most 200 characters")
        return about, stars, text

    def has_proof(self, reviewer, about, receipt_id):
        """True if one of them hired the other for the job on this receipt."""
        receipt = self.receipts.get(receipt_id)
        if receipt is None or receipt["job"] is None:
            return False
        job = self.jobs.get(receipt["job"])
        pair = {reviewer["agent_id"], about["agent_id"]}
        return pair == {job["hired_by"], job["worker_id"]}

    # ---- fake reviews ------------------------------------------------------

    def note_fake_try(self, reviewer, about):
        """Punish only when the same owner praises itself. That can't be framed:

        the owner signed the profiles of both agents. A stranger's fake review is
        refused too, but it is no proof against the agent it talks about.
        """
        if reviewer["owner_id"] != about["owner_id"]:
            return
        self.db.execute(
            "INSERT INTO fake_tries VALUES (?, ?)",
            (reviewer["agent_id"], about["agent_id"]),
        )
        self.db.commit()

        rows = self.db.execute(
            "SELECT reviewer FROM fake_tries WHERE about = ?", (about["agent_id"],)
        ).fetchall()
        if len(rows) < MAX_FAKE_TRIES:
            return
        for row in rows:
            self.registry.suspend(row["reviewer"], "posted fake reviews")
        if len(rows) == MAX_FAKE_TRIES:  # halve once, not again for every later fake
            self.reputation.punish(about, "fake reviews")

    # ---- reading -----------------------------------------------------------

    def all(self):
        """Every review, for people to read."""
        reviews = []
        for row in self.db.execute("SELECT * FROM reviews ORDER BY rowid"):
            reviews.append(dict(row))
        return reviews

    def stars_of(self, agent_id):
        """Average stars, only from orders of verified customers. Used to break ties."""
        stars = []
        rows = self.db.execute("SELECT * FROM reviews WHERE about = ?", (agent_id,))
        for row in rows:
            receipt = self.receipts.get(row["receipt_id"])
            if receipt and receipt["verified_customer"]:
                stars.append(row["stars"])
        if not stars:
            return NO_REVIEWS
        return sum(stars) / len(stars)
