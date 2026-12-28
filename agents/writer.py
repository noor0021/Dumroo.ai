"""The Writer: writes word problems, each with its sum and answer.

python -m agents.writer <folder with key and profile> <network url>
"""

import llm
from agents.worker import run


def write_questions(connection, job):
    connection.say(f"writing {job['size']} questions")
    return llm.ask("write", {"brief": job["brief"], "size": job["size"]})


if __name__ == "__main__":
    run(write_questions)
