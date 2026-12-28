"""Real jobs between agents, played step by step. Used by the ring and the sleeper.

No AI is needed here: the questions are simple and made by code.
"""

from network.jobs import PLAN, SOLVE, WRITE


def make_questions(size):
    work = []
    for number in range(size):
        bottom = number + 2
        work.append(
            {
                "question": f"What is 1/{bottom} and 1/{bottom} together?",
                "sum": f"1/{bottom} + 1/{bottom}",
                "answer": f"2/{bottom}",
            }
        )
    return work


def solve_honestly(questions):
    """Read the number from the words and work it out again."""
    work = []
    for question in questions:
        fraction = question.split()[2]
        bottom = fraction.split("/")[1]
        work.append({"sum": f"2 * {fraction}", "answer": f"2/{bottom}"})
    return work


def cheat(questions):
    """A made-up answer for every question. It is always wrong here."""
    work = []
    for _ in questions:
        work.append({"sum": "3 + 4", "answer": "7"})
    return work


def hire(boss, worker, skill, **details):
    """boss hires worker directly, and worker accepts. Returns the job."""
    job = boss.hire({"agent_id": worker.keys.id}, skill, "fractions", **details)
    return worker.send("/jobs/accept", "accept", {"job_id": job["job_id"]})


def deliver(worker, job, work):
    body = {"job_id": job["job_id"], "work": work}
    return worker.send("/jobs/deliver", "deliver", body)


def write_worksheet(customer, planner, writer, size):
    """Customer hires Planner, Planner hires Writer. Returns both jobs."""
    plan_job = hire(customer, planner, PLAN, size=size)
    write_job = hire(planner, writer, WRITE, parent_job=plan_job["job_id"])
    deliver(writer, write_job, make_questions(size))
    return plan_job, write_job


def check_worksheet(planner, solver, write_job, do_work):
    """Planner hires Solver. do_work turns the questions into answers."""
    solve_job = hire(
        planner,
        solver,
        SOLVE,
        parent_job=write_job["parent_job"],
        checks=write_job["job_id"],
    )
    questions = []
    for job in solver.send("/jobs/mine", "mine", {}):
        if job["job_id"] == solve_job["job_id"]:
            questions = job["questions"]
    return deliver(solver, solve_job, do_work(questions))
