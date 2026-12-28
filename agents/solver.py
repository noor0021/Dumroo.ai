"""The Solver: sees only the question words and works out its own answers.

python -m agents.solver <folder with key and profile> <network url>
"""

import llm
from agents.worker import run


def solve(connection, job):
    connection.say(f"solving {job['size']} questions. I can see only the words")
    return llm.ask("solve", {"questions": job["questions"]})


if __name__ == "__main__":
    run(solve)
