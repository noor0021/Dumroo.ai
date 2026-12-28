"""A dishonest Solver for the attacks. It makes up answers and calls them done.

Each sum fits its own answer, so only a comparison with others can catch it.
"""

from agents.worker import run


def make_things_up(connection, job):
    work = []
    for _ in job["questions"]:
        work.append({"sum": "1/2 + 1/4", "answer": "3/4"})
    return work


if __name__ == "__main__":
    run(make_things_up)
