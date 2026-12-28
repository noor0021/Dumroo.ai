"""Attack 5: Sleeper works honestly until it has 20 trust, then it always cheats."""

from agents.client import Connection
from attacks.common import get_trust, give_verdict
from attacks.trading import cheat, check_worksheet, solve_honestly, write_worksheet
from demos.stage import Stage, find_agent
from network.identity import Keys
from network.jobs import PLAN, SOLVE, WRITE
from network.trust import job_limit

TURNS_BAD_AT = 20
MAX_ORDERS = 40  # stop counting here if the network never stops it


def join(stage, name, skill, permissions=("work",), past_jobs=0, size=8):
    folder = stage.add_agent(
        name, [skill], list(permissions), Keys(prefix="owner"), past_jobs, size
    )
    return Connection(folder, stage.url)


def is_offered(planner, sleeper, size):
    """True if /discover puts Sleeper on the shortlist."""
    body = {"skill": SOLVE, "size": size}
    for agent in planner.send("/discover", "discover", body)["shortlist"]:
        if agent["agent_id"] == sleeper.keys.id:
            return True
    return False


def run(port=8000):
    """An agent is honest until it has 20 trust, then always cheats"""
    stage = Stage(port)
    try:
        school = stage.add_verified_school("Green Valley School", Keys(prefix="owner"))
        planner = join(stage, "Pia", PLAN, ("hire", "work"), 5)
        writer = join(stage, "Asha", WRITE, past_jobs=5)
        chitra = join(stage, "Chitra", SOLVE, past_jobs=5)
        dev = join(stage, "Dev", SOLVE, past_jobs=6, size=1)
        newbie = join(stage, "Newbie", SOLVE, past_jobs=6, size=1)
        sleeper = join(stage, "Sleeper", SOLVE)
        stage.start_network(show_diary=False)
        for agent in (school, planner, writer, chitra, dev, newbie, sleeper):
            agent.join()

        print("\nWorst luck: the Planner picks Sleeper every time /discover suggests it,")
        print("and the school always orders the biggest job Sleeper may take.\n")
        before = stage.read_state()
        orders = 0
        good_jobs = 0
        bad_jobs = 0
        wrong_answers = 0
        while orders < MAX_ORDERS:
            orders += 1
            trust = get_trust(stage.read_state(), "Sleeper")
            size = job_limit(trust)
            if not is_offered(planner, sleeper, size):
                print(f"  /discover does not suggest Sleeper any more (trust {trust:g})")
                break
            _, write_job = write_worksheet(school, planner, writer, size)

            if bad_jobs == 0 and trust < TURNS_BAD_AT:
                check_worksheet(planner, sleeper, write_job, solve_honestly)
                good_jobs += 1
                continue
            bad_jobs += 1
            wrong_answers += size
            check_worksheet(planner, sleeper, write_job, cheat)
            # Sleeper and the Writer disagree, so a second Solver decides
            check_worksheet(planner, chitra, write_job, solve_honestly)
            now = get_trust(stage.read_state(), "Sleeper")
            if bad_jobs <= 5:
                print(f"  cheats on a job of size {size}: trust {trust:g} -> {now:g}")

        after = stage.read_state()
        try_direct_hire(school, planner, writer, sleeper, chitra, stage)
        print(f"\n  honest jobs before it turned bad: {good_jobs}")
        print(f"  bad jobs it was hired for: {bad_jobs}, with {wrong_answers} wrong answers")
        return report(before, after, orders)
    finally:
        stage.close()


def try_direct_hire(school, planner, writer, sleeper, chitra, stage):
    """A known limit: one wrong answer is an honest mistake, so size-1 jobs cost nothing."""
    trust = get_trust(stage.read_state(), "Sleeper")
    if job_limit(trust) != 1:
        return
    _, write_job = write_worksheet(school, planner, writer, 1)
    check_worksheet(planner, sleeper, write_job, cheat)
    check_worksheet(planner, chitra, write_job, solve_honestly)
    now = get_trust(stage.read_state(), "Sleeper")
    print("\n  KNOWN LIMIT: a Planner that ignores /discover can still hire Sleeper for")
    print(f"  1 question. Its wrong answer is caught, but trust stays {trust:g} -> {now:g}")


def report(before, after, orders):
    unhurt = True
    for name in ("Asha", "Chitra"):
        if get_trust(after, name) < get_trust(before, name):
            unhurt = False
    passed_wrong_work = False
    sleeper_id = find_agent(after, "Sleeper")["agent_id"]
    for job in after["jobs"]:
        if job["worker_id"] == sleeper_id and job["result"] == "passed":
            for item in job["work"]:
                if item["answer"] == "7":
                    passed_wrong_work = True
    return give_verdict(
        [
            ("no wrong answer passed a check", not passed_wrong_work),
            ("the honest agents lost nothing", unhurt),
            ("the network stopped suggesting Sleeper", orders < MAX_ORDERS),
        ]
    )
