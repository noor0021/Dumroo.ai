"""The list of jobs. It only stores and shows them; hiring.py and judge.py decide.

States: offered -> accepted -> delivered -> finished, or handed back ("not sure").
"""

import json
import secrets

PLAN = "plan-worksheet"
WRITE = "write-questions"
SOLVE = "solve-fractions"

TABLE = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id TEXT PRIMARY KEY,
    first_job TEXT NOT NULL,   -- the customer's job that started everything
    parent_job TEXT,           -- the job this one was made for
    checks TEXT,               -- for a Solver: the Writer's job it checks
    skill TEXT NOT NULL,
    size INTEGER NOT NULL,
    brief TEXT NOT NULL,       -- what to do, in words
    hired_by TEXT NOT NULL,
    worker_id TEXT NOT NULL,
    state TEXT NOT NULL,
    result TEXT,
    work TEXT
)
"""


class Jobs:
    def __init__(self, db):
        self.db = db
        self.db.execute(TABLE)

    def add(self, skill, size, brief, hired_by, worker_id, parent=None, checks=None):
        """Save a new job and return it. parent and checks are jobs, or None."""
        job_id = "job_" + secrets.token_hex(8)
        first_job = job_id
        parent_id = None
        checks_id = None
        if parent:
            first_job = parent["first_job"]
            parent_id = parent["job_id"]
        if checks:
            checks_id = checks["job_id"]

        self.db.execute(
            "INSERT INTO jobs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'offered', NULL, NULL)",
            (job_id, first_job, parent_id, checks_id, skill, size, brief, hired_by, worker_id),
        )
        self.db.commit()
        return self.get(job_id)

    def get(self, job_id):
        """One job, or None."""
        if not isinstance(job_id, str):
            return None
        row = self.db.execute("SELECT * FROM jobs WHERE job_id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        return to_job(row)

    def all(self):
        """Every job, oldest first."""
        jobs = []
        for row in self.db.execute("SELECT * FROM jobs ORDER BY rowid"):
            jobs.append(to_job(row))
        return jobs

    def of_worker(self, agent_id):
        """The jobs this agent was hired for."""
        jobs = []
        for row in self.db.execute(
            "SELECT * FROM jobs WHERE worker_id = ? ORDER BY rowid", (agent_id,)
        ):
            jobs.append(to_job(row))
        return jobs

    def checks_of(self, write_job):
        """Every Solver job that checks this Writer job, oldest first."""
        jobs = []
        for row in self.db.execute(
            "SELECT * FROM jobs WHERE checks = ? ORDER BY rowid", (write_job["job_id"],)
        ):
            jobs.append(to_job(row))
        return jobs

    def set_state(self, job, state):
        self.db.execute(
            "UPDATE jobs SET state = ? WHERE job_id = ?", (state, job["job_id"])
        )
        self.db.commit()

    def save_work(self, job, work):
        self.db.execute(
            "UPDATE jobs SET state = 'delivered', work = ? WHERE job_id = ?",
            (json.dumps(work), job["job_id"]),
        )
        self.db.commit()

    def finish(self, job, result):
        self.db.execute(
            "UPDATE jobs SET state = 'finished', result = ? WHERE job_id = ?",
            (result, job["job_id"]),
        )
        self.db.commit()

    # ---- what other people may see -----------------------------------------

    def public_view(self, job):
        """A job without its work, unless that work has passed its check."""
        view = dict(job)
        if not self.work_is_public(job):
            view["work"] = None
        return view

    def work_is_public(self, job):
        """A Solver's work stays hidden until the Writer's job has passed too.

        Otherwise the next Solver could copy it instead of working it out.
        """
        if job["skill"] == SOLVE:
            write_job = self.get(job["checks"])
            return write_job["result"] == "passed"
        return job["result"] == "passed"

    def worker_view(self, job):
        """What the hired agent sees. A Solver also gets the questions, words only."""
        view = self.public_view(job)
        if job["skill"] == SOLVE:
            view["questions"] = self.question_words(job["checks"])
        return view

    def question_words(self, write_job_id):
        """Only the words. The Writer's sums and answers never leave this function."""
        words = []
        for item in self.get(write_job_id)["work"]:
            words.append(item["question"])
        return words


def to_job(row):
    job = dict(row)
    if job["work"] is not None:
        job["work"] = json.loads(job["work"])
    return job
