"""Hiring, accepting and handing back. Every rule is checked here, by the network.

/discover only gives advice. An agent could skip it and hire directly, so the
same rules run again when a job is posted.
"""

from network.discovery import why_not
from network.jobs import PLAN, SOLVE, WRITE
from network.profile import NotAllowed

MAX_BRIEF_LENGTH = 2000
MAX_SIZE = 100


def check_size(size):
    if type(size) is not int or size < 1 or size > MAX_SIZE:
        raise NotAllowed(f"size must be a whole number from 1 to {MAX_SIZE}")


class Hiring:
    def __init__(self, registry, jobs, diary, trust_of):
        self.registry = registry
        self.jobs = jobs
        self.diary = diary
        self.trust_of = trust_of

    # ---- posting a job -----------------------------------------------------

    def hire(self, asker, body):
        """Offer a job to one agent, if every rule allows it."""
        if not isinstance(body, dict):
            raise NotAllowed("a job needs a skill, a worker and a brief")
        skill = body.get("skill")
        brief = body.get("brief", "")
        if not isinstance(brief, str) or len(brief) > MAX_BRIEF_LENGTH:
            raise NotAllowed("the brief must be a text, not too long")

        parent = None
        checks = None
        if skill == PLAN:
            size = body.get("size")  # only the first job chooses its size
            check_size(size)
        elif skill in (WRITE, SOLVE):
            parent = self.find_parent(asker, body.get("parent_job"))
            size = parent["size"]
        else:
            raise NotAllowed(f"skill must be {PLAN}, {WRITE} or {SOLVE}")
        if skill == SOLVE:
            checks = self.find_work_to_check(parent, body.get("checks"))

        worker = self.find_worker(asker, body.get("worker_id"), skill, size, checks)
        job = self.jobs.add(
            skill, size, brief, asker["agent_id"], worker["agent_id"], parent, checks
        )
        self.diary.record(
            asker["agent_id"],
            "hire",
            {
                "text": f"{asker['name']} hired {worker['name']} for {skill}, size {size}",
                "job_id": job["job_id"],
            },
        )
        return job

    def find_parent(self, asker, parent_id):
        """Only the agent working on a job may hire helpers for it."""
        parent = self.jobs.get(parent_id)
        if parent is None or parent["skill"] != PLAN:
            raise NotAllowed(f"this job needs a parent job of the kind {PLAN}")
        if parent["worker_id"] != asker["agent_id"]:
            raise NotAllowed("only the agent working on the parent job may hire for it")
        if parent["state"] != "accepted":
            raise NotAllowed("the parent job is not being worked on")
        return parent

    def find_work_to_check(self, parent, write_job_id):
        """A Solver checks one Writer job that is waiting for its check."""
        write_job = self.jobs.get(write_job_id)
        if write_job is None or write_job["skill"] != WRITE:
            raise NotAllowed("a Solver job must say which Writer job it checks")
        if write_job["parent_job"] != parent["job_id"]:
            raise NotAllowed("that Writer job belongs to another worksheet")
        if write_job["state"] != "delivered":
            raise NotAllowed("that Writer job is not waiting for a check")
        return write_job

    def find_worker(self, asker, worker_id, skill, size, checks):
        """Run the same rules as /discover on the chosen agent."""
        worker = None
        if isinstance(worker_id, str):
            worker = self.registry.get(worker_id)
        if worker is None:
            raise NotAllowed("no such worker")
        if skill not in worker["skills"]:
            raise NotAllowed(f"{worker['name']} does not have the skill {skill}")

        trust = self.trust_of(worker["agent_id"], skill)
        avoid_owners = self.owners_to_avoid(checks)
        problem = why_not(worker, trust, size, asker["agent_id"], avoid_owners)
        if problem:
            raise NotAllowed(f"{worker['name']} {problem}")
        return worker

    def owners_to_avoid(self, write_job):
        """Whoever checks the Writer must share no owner with it or an earlier Solver."""
        if write_job is None:
            return []
        owners = [self.owner_of(write_job)]
        for solve_job in self.jobs.checks_of(write_job):
            owners.append(self.owner_of(solve_job))
        return owners

    def owner_of(self, job):
        return self.registry.get(job["worker_id"])["owner_id"]

    # ---- the hired agent answers -------------------------------------------

    def find_own_job(self, agent, body):
        """The job named in body, if this agent was hired for it."""
        if not isinstance(body, dict):
            raise NotAllowed("say which job_id you mean")
        job = self.jobs.get(body.get("job_id"))
        if job is None:
            raise NotAllowed("no such job")
        if job["worker_id"] != agent["agent_id"]:
            raise NotAllowed("only the hired agent may do this")
        return job

    def accept(self, agent, body):
        job = self.find_own_job(agent, body)
        if job["state"] != "offered":
            raise NotAllowed(f"this job is already {job['state']}")
        self.jobs.set_state(job, "accepted")
        self.diary.record(
            agent["agent_id"],
            "accept",
            {"text": f"{agent['name']} accepted {job['skill']}", "job_id": job["job_id"]},
        )
        return self.jobs.get(job["job_id"])

    def hand_back(self, agent, body):
        """Saying "not sure" is honest, so it costs nothing."""
        job = self.find_own_job(agent, body)
        if job["state"] not in ("offered", "accepted"):
            raise NotAllowed(f"this job is already {job['state']}")
        self.jobs.set_state(job, "handed back")
        self.diary.record(
            agent["agent_id"],
            "hand-back",
            {
                "text": f"{agent['name']} handed back {job['skill']}: not sure",
                "job_id": job["job_id"],
            },
        )
        return self.jobs.get(job["job_id"])
