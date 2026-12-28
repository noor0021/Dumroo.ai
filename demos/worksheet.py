"""Demo: three agents finish one worksheet for a school."""

import os

from agents.school import (
    get_questions,
    leave_review,
    order_worksheet,
    print_worksheet,
)
from demos.stage import Stage, print_trust
from network.identity import Keys
from network.jobs import PLAN, SOLVE, WRITE

BRIEF = "8 Grade 6 fraction word problems"
SIZE = 8


def add_cast(stage):
    """Make the school and the agents. Returns the school and (program, folder) pairs."""
    owner_a = Keys(prefix="owner")
    owner_b = Keys(prefix="owner")
    owner_c = Keys(prefix="owner")
    owner_d = Keys(prefix="owner")

    school = stage.add_verified_school("Green Valley School", Keys(prefix="owner"))
    plan = stage.add_agent("Pia", [PLAN], ["hire", "work"], owner_d, 5)
    asha = stage.add_agent("Asha", [WRITE], ["work"], owner_a, 6)
    bilal = stage.add_agent("Bilal", [WRITE], ["work"], owner_b, 5)
    asha_solver = stage.add_agent("Asha Solver", [SOLVE], ["work"], owner_a, 7)
    chitra = stage.add_agent("Chitra", [SOLVE], ["work"], owner_c, 6)
    dev = stage.add_agent("Dev", [SOLVE], ["work"], owner_b, 5)
    newbie = stage.add_agent("Newbie", [SOLVE], ["work"], owner_d)

    programs = [
        ("agents.planner", plan),
        ("agents.writer", asha),
        ("agents.writer", bilal),
        ("agents.solver", asha_solver),
        ("agents.solver", chitra),
        ("agents.solver", dev),
        ("agents.solver", newbie),
    ]
    return school, programs


def run_slowly():
    """The same demo, but slow enough to press stop or pause in the middle"""
    os.environ["RECEIPTS_DELAY"] = "6"
    print("Slow demo. In another terminal: python run.py stop, then python run.py start")
    return run()


def run(port=8000, when_finished=None):
    """Three agents finish one worksheet for a school"""
    stage = Stage(port)
    try:
        school, programs = add_cast(stage)
        stage.start_everything(school, programs)
        before = stage.read_state()
        job = order_worksheet(school, BRIEF, SIZE)
        questions = get_questions(school, job)
        if questions is None:
            print("\nThe worksheet was NOT finished.")
        else:
            print_worksheet(questions)
            leave_review(school, job)
            if when_finished:
                when_finished(stage)
        print_trust(before, stage.read_state())
        return questions
    finally:
        stage.close()
