"""The rules for earning and losing trust."""

from network.customers import is_verified
from network.trust import PENALTIES, count_failures, count_trust


class Reputation:
    def __init__(self, registry, jobs, receipts, diary):
        self.registry = registry
        self.jobs = jobs
        self.receipts = receipts
        self.diary = diary

    def trust_of(self, agent_id, skill):
        """Trust is never stored. It is always counted again from the receipts."""
        return count_trust(self.receipts.of_agent(agent_id, skill))

    def failures_of(self, agent_id, skill):
        return count_failures(self.receipts.of_agent(agent_id, skill))

    def give_receipt(self, job, result, wrong):
        """Write the receipt of a checked job and show what it did to trust."""
        worker = self.registry.get(job["worker_id"])
        before = self.trust_of(worker["agent_id"], job["skill"])

        first_job = self.jobs.get(job["first_job"])
        customer = first_job["hired_by"]
        points = self.count_points(job, result, customer)
        self.receipts.write(
            worker["agent_id"],
            job["skill"],
            result,
            points,
            job,
            customer,
            is_verified(self.registry.db, customer),
        )

        after = self.trust_of(worker["agent_id"], job["skill"])
        text = f"checked {worker['name']}'s {job['skill']}: {result}, {wrong} wrong."
        text += f" Trust {before:g} -> {after:g}"
        self.diary.record(
            worker["agent_id"], "check", {"text": text, "job_id": job["job_id"]}
        )
        if result in PENALTIES:
            self.suspend_if_too_low(worker, after)

    def count_points(self, job, result, customer):
        """Points = the size of the job, but only for real, paid work."""
        if result != "passed":
            return 0
        if not is_verified(self.registry.db, customer):
            return 0
        # Each skill is paid once per first job. Hiring more helpers creates nothing.
        for receipt in self.receipts.all():
            same_order = receipt["first_job"] == job["first_job"]
            if same_order and receipt["skill"] == job["skill"] and receipt["points"] > 0:
                return 0
        return job["size"]

    def punish(self, agent, reason):
        """Halve an agent's trust in every skill it ever earned some.

        The skills come from its receipts, not its profile. Otherwise it could remove
        a skill just before it is caught, and add it again later.
        """
        best = 0
        for skill in self.receipts.skills_of(agent["agent_id"]):
            before = self.trust_of(agent["agent_id"], skill)
            self.receipts.write(agent["agent_id"], skill, reason)
            after = self.trust_of(agent["agent_id"], skill)
            text = f"{agent['name']} is punished for {reason}."
            text += f" Trust in {skill} {before:g} -> {after:g}"
            self.diary.record(agent["agent_id"], "punish", {"text": text})
            best = max(best, after)
        self.suspend_if_too_low(agent, best)

    def suspend_if_too_low(self, agent, trust):
        if trust < 1:
            reason = "trust fell below 1 after a penalty"
            self.registry.suspend(agent["agent_id"], reason)
            self.diary.record(
                agent["agent_id"],
                "suspend",
                {"text": f"{agent['name']} is suspended: {reason}"},
            )
