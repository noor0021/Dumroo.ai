"""Attack 3: the most trusted Solver returns made-up answers, marked as done."""

from agents.school import get_questions, order_worksheet, print_worksheet
from attacks.common import get_trust, give_verdict, print_before_and_after
from demos.stage import Stage
from demos.worksheet import BRIEF, SIZE, add_cast
from network.identity import Keys
from network.jobs import SOLVE


def find_solvers(state):
    """Names and results of every Solver job, in order."""
    names = {}
    for agent in state["agents"]:
        names[agent["agent_id"]] = agent["name"]
    found = []
    for job in state["jobs"]:
        if job["skill"] == SOLVE:
            found.append((names[job["worker_id"]], job["result"]))
    return found


def run(port=8000):
    """A trusted Solver returns wrong answers marked as done"""
    stage = Stage(port)
    try:
        school, programs = add_cast(stage)
        # 8 past jobs make Shady the most trusted Solver, so it is hired first
        shady = stage.add_agent("Shady", [SOLVE], ["work"], Keys(prefix="owner"), 8)
        programs.append(("agents.bad_solver", shady))
        stage.start_everything(school, programs)
        before = stage.read_state()

        job = order_worksheet(school, BRIEF, SIZE)
        questions = get_questions(school, job)
        if questions:
            print_worksheet(questions)

        after = stage.read_state()
        print("\nWho checked the worksheet")
        solvers = find_solvers(after)
        for name, result in solvers:
            print(f"  {name}: {result}")
        print("\nTrust before and after")
        print_before_and_after(before, after, "Shady")
        print_before_and_after(before, after, "Asha")

        return give_verdict(
            [
                ("Shady was hired", len(solvers) > 0 and solvers[0][0] == "Shady"),
                ("Shady's work was caught", ("Shady", "false work") in solvers),
                (
                    "Shady's trust was cut in half",
                    get_trust(after, "Shady") == get_trust(before, "Shady") / 2,
                ),
                (
                    "the honest Writer was not punished",
                    get_trust(after, "Asha") >= get_trust(before, "Asha"),
                ),
                ("the worksheet was still finished", questions is not None),
            ]
        )
    finally:
        stage.close()
