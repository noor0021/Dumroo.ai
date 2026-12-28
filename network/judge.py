"""Takes in finished work, has it checked, and decides the result of each job."""

from network import checker
from network.jobs import PLAN, WRITE
from network.profile import NotAllowed
from network.work import check_solver_work, check_writer_work


class Judge:
    def __init__(self, registry, jobs, hiring, diary):
        self.registry = registry
        self.jobs = jobs
        self.hiring = hiring
        self.diary = diary

    def deliver(self, agent, body):
        """Only the hired agent can deliver, and only once."""
        job = self.hiring.find_own_job(agent, body)
        if job["state"] != "accepted":
            raise NotAllowed(f"this job is {job['state']}, so it can't be delivered")

        work = body.get("work")
        if job["skill"] == PLAN:
            self.take_plan(agent, job, work)
        elif job["skill"] == WRITE:
            check_writer_work(work, job["size"])
            self.save(agent, job, work)
        else:
            self.take_solutions(agent, job, work)
        return self.jobs.get(job["job_id"])

    def save(self, agent, job, work):
        self.jobs.save_work(job, work)
        self.log(agent, "deliver", f"{agent['name']} delivered {job['skill']}", job)

    def take_plan(self, agent, job, work):
        """A Planner can only deliver a worksheet that has already passed its check."""
        write_job = None
        if isinstance(work, dict):
            write_job = self.jobs.get(work.get("write_job"))
        if write_job is None or write_job["skill"] != WRITE:
            raise NotAllowed("say which write_job is the finished worksheet")
        if write_job["parent_job"] != job["job_id"]:
            raise NotAllowed("that worksheet belongs to another job")
        if write_job["result"] != "passed":
            raise NotAllowed("that worksheet has not passed its check")

        self.save(agent, job, {"write_job": write_job["job_id"]})
        self.finish(job, "passed")

    def take_solutions(self, agent, job, work):
        write_job = self.jobs.get(job["checks"])
        if write_job["state"] != "delivered":
            raise NotAllowed("the check of this worksheet is already over")
        check_solver_work(work, job["size"])
        self.save(agent, job, work)
        self.check_worksheet(write_job)

    # ---- the check ---------------------------------------------------------

    def check_worksheet(self, write_job):
        """Compare the Writer with every Solver whose work is waiting."""
        solve_jobs = []
        for solve_job in self.jobs.checks_of(write_job):
            if solve_job["state"] == "delivered":
                solve_jobs.append(solve_job)

        works = [write_job["work"]]
        for solve_job in solve_jobs:
            works.append(solve_job["work"])
        report = checker.compare(works)

        # Two sides can't settle a dispute. Wait for a second Solver.
        if report["disputed"] > 0 and len(solve_jobs) == 1:
            text = f"the two sides disagree on {report['disputed']} of {len(works[0])} questions"
            self.log(None, "dispute", text + ", so a second Solver must decide", write_job)
            return

        for number in range(len(solve_jobs)):
            result = checker.get_result(report["wrong"][number + 1], report["unconfirmed"])
            self.finish(solve_jobs[number], result, report["wrong"][number + 1])

        writer_result = checker.get_result(report["wrong"][0], report["unconfirmed"])
        if writer_result == "not confirmed":
            # The Writer did nothing wrong, so its work may be checked again.
            self.log(None, "check", "the worksheet needs another Solver", write_job)
        else:
            self.finish(write_job, writer_result, report["wrong"][0])

    def finish(self, job, result, wrong=0):
        self.jobs.finish(job, result)
        worker = self.registry.get(job["worker_id"])
        text = f"checked {worker['name']}'s {job['skill']}: {result}, {wrong} wrong"
        self.log(worker, "check", text, job)

    def log(self, agent, action, text, job):
        agent_id = "network"
        if agent:
            agent_id = agent["agent_id"]
        self.diary.record(agent_id, action, {"text": text, "job_id": job["job_id"]})
