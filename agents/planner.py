"""The Planner: turns a school's brief into a checked worksheet by hiring others.

python -m agents.planner <folder with key and profile> <network url>
"""

import llm
from agents.client import Refused
from agents.worker import run
from network.jobs import SOLVE, WRITE

MAX_TRIES = 3


def make_worksheet(connection, job):
    """Hire Writers until one worksheet passes. Give up honestly after 3 tries."""
    topics = llm.ask("plan", {"brief": job["brief"], "size": job["size"]})
    if topics is None:
        return None
    plan = "; ".join(str(topic) for topic in topics)
    connection.say("my plan: " + plan)

    avoid_owners = []  # owners who already failed at writing
    for attempt in range(MAX_TRIES):
        write_job = hire_and_wait(connection, job, WRITE, avoid_owners, plan)
        if write_job is None:
            break
        if write_job["state"] == "delivered":
            write_job = get_it_checked(connection, job, write_job)
            if write_job["result"] == "passed":
                connection.say("the worksheet passed its check")
                return {"write_job": write_job["job_id"]}

        connection.say(f"try {attempt + 1} of {MAX_TRIES} did not give a good worksheet")
        avoid_owners.append(owner_of(connection, write_job))

    connection.say("I FAILED: I could not get a worksheet that passes its check")
    return None


def get_it_checked(connection, job, write_job):
    """Hire Solvers with other owners until the Writer's job has a result."""
    avoid_owners = [owner_of(connection, write_job)]
    for attempt in range(MAX_TRIES):
        brief = "Solve every question. Give your own sum and answer."
        solve_job = hire_and_wait(
            connection, job, SOLVE, avoid_owners, brief, checks=write_job["job_id"]
        )
        write_job = connection.get("/jobs/" + write_job["job_id"])
        if solve_job is None or write_job["state"] == "finished":
            break
        connection.say("there is no final result yet, so I need another Solver")
        avoid_owners.append(owner_of(connection, solve_job))
    return write_job


def hire_and_wait(connection, job, skill, avoid_owners, brief, **details):
    """Find someone, hire them and wait. Returns None if nobody can be hired."""
    worker = connection.find_partner(skill, job["size"], avoid_owners)
    if worker is None:
        connection.say(f"nobody is left for {skill}")
        return None
    connection.say(f"I pick {worker['name']}")
    try:
        hired = connection.hire(worker, skill, brief, parent_job=job["job_id"], **details)
    except Refused as problem:
        connection.say(f"I could not hire {worker['name']}: {problem}")
        return None
    return connection.wait_for(hired)


def owner_of(connection, job):
    return connection.get("/agents/" + job["worker_id"])["owner_id"]


if __name__ == "__main__":
    run(make_worksheet)
