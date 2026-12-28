"""A small network inside the test, with short ways to do common things."""

from fastapi.testclient import TestClient

from network.identity import Keys, sign_message
from network.jobs import PLAN, SOLVE, WRITE
from network.receipts import Receipts
from network.registry import Registry, sign_profile
from network.server import create_app


class TestNetwork:
    __test__ = False  # this is a helper, not a test

    def __init__(self):
        self.registry = Registry()
        network_keys = Keys(prefix="network")
        self.receipts = Receipts(self.registry.db, network_keys)
        self.token = "the-secret-token"
        self.client = TestClient(create_app(self.registry, network_keys, self.token))

    def press(self, action, agent=None):
        """A human presses a button."""
        body = {"token": self.token, "action": action}
        if agent:
            body["agent_id"] = agent.id
        answer = self.client.post("/control", json=body)
        assert answer.status_code == 200, answer.text

    def trust_of(self, agent, skill):
        """The trust everyone can see on /state."""
        for shown in self.client.get("/state").json()["agents"]:
            if shown["agent_id"] == agent.id:
                for item in shown["skills"]:
                    if item["skill"] == skill:
                        return item["trust"]

    def join(self, name, skills, permissions=("work",), trust=0, owner=None):
        """Add an agent and return its keys."""
        if owner is None:
            owner = Keys(prefix="owner")
        agent = Keys()
        profile = sign_profile(owner, agent.id, name, skills, permissions)
        self.must(agent, "/agents", "register", profile)
        if trust > 0:
            for skill in skills:
                self.receipts.add_made_up_history(agent.id, skill, 1, trust)
        return agent

    def send(self, agent, path, action, body):
        return self.client.post(path, json=sign_message(agent, action, body))

    def must(self, agent, path, action, body):
        """Send a request that has to work, and return the answer."""
        answer = self.send(agent, path, action, body)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def refused(self, agent, path, action, body):
        """Send a request that has to be refused, and return the reason."""
        answer = self.send(agent, path, action, body)
        assert answer.status_code == 403, answer.text
        return answer.json()["refused"]

    def job(self, job):
        return self.client.get("/jobs/" + job["job_id"]).json()

    # ---- a normal worksheet, step by step ----------------------------------

    def add_cast(self, trust=40):
        self.school = self.join("School", [], ["hire"])
        self.planner = self.join("Planner", [PLAN], ["hire", "work"], trust)
        self.writer = self.join("Writer", [WRITE], trust=trust)
        self.solver = self.join("Solver", [SOLVE], trust=trust)
        self.solver2 = self.join("Solver Two", [SOLVE], trust=trust)
        self.solver3 = self.join("Solver Three", [SOLVE], trust=trust)

    def order(self, size, school=None, planner=None):
        """The school hires the Planner, and the Planner accepts."""
        planner = planner or self.planner
        body = {"skill": PLAN, "size": size, "worker_id": planner.id, "brief": "fractions"}
        job = self.must(school or self.school, "/jobs/hire", "hire", body)
        return self.accept(planner, job)

    def accept(self, agent, job):
        return self.must(agent, "/jobs/accept", "accept", {"job_id": job["job_id"]})

    def deliver(self, agent, job, work):
        body = {"job_id": job["job_id"], "work": work}
        return self.must(agent, "/jobs/deliver", "deliver", body)

    def hire_writer(self, plan_job, writer=None, planner=None):
        writer = writer or self.writer
        body = {"skill": WRITE, "worker_id": writer.id, "parent_job": plan_job["job_id"]}
        job = self.must(planner or self.planner, "/jobs/hire", "hire", body)
        return self.accept(writer, job)

    def solver_body(self, write_job, solver):
        return {
            "skill": SOLVE,
            "worker_id": solver.id,
            "parent_job": write_job["parent_job"],
            "checks": write_job["job_id"],
        }

    def hire_solver(self, write_job, solver=None, planner=None):
        solver = solver or self.solver
        body = self.solver_body(write_job, solver)
        job = self.must(planner or self.planner, "/jobs/hire", "hire", body)
        return self.accept(solver, job)


def questions(sums):
    """Writer's work from pairs like ("1/2 + 1/4", "3/4")."""
    work = []
    for number in range(len(sums)):
        item = {"question": f"Question number {number + 1}?"}
        item["sum"], item["answer"] = sums[number]
        work.append(item)
    return work


def solutions(sums):
    """Solver's work from the same kind of pairs."""
    work = []
    for sum_text, answer in sums:
        work.append({"sum": sum_text, "answer": answer})
    return work
