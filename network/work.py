"""Is delivered work in the right shape? Whether it is correct is checked later.

Error texts never repeat the work itself: they end up in the public log, where the
Solver could read the Writer's answers.
"""

from network.checker import Unreadable, read_answer, read_sum
from network.profile import NotAllowed

MAX_QUESTION_LENGTH = 400


def check_list(work, size, fields):
    """The work must be a list of `size` items that have exactly these fields."""
    if not isinstance(work, list) or len(work) != size:
        raise NotAllowed(f"the work must be a list of exactly {size} items")
    for number in range(size):
        item = work[number]
        if not isinstance(item, dict) or set(item) != fields:
            raise NotAllowed(f"item {number + 1} must have only: " + ", ".join(sorted(fields)))


def check_sums(work):
    """Every sum and answer must be readable."""
    for number in range(len(work)):
        try:
            read_sum(work[number]["sum"])
        except Unreadable as problem:
            raise NotAllowed(f"item {number + 1}: can't read the sum: {problem}") from None
        try:
            read_answer(work[number]["answer"])
        except Unreadable as problem:
            raise NotAllowed(f"item {number + 1}: can't read the answer: {problem}") from None


def check_writer_work(work, size):
    """A Writer delivers question, sum and answer. No question may appear twice."""
    check_list(work, size, {"question", "sum", "answer"})
    seen = []
    for number in range(size):
        question = work[number]["question"]
        if not isinstance(question, str) or len(question) > MAX_QUESTION_LENGTH:
            raise NotAllowed(f"item {number + 1}: the question must be a short text")
        shape = " ".join(question.lower().split())
        if shape == "":
            raise NotAllowed(f"item {number + 1}: the question is empty")
        if shape in seen:
            raise NotAllowed(f"item {number + 1}: this question appears twice")
        seen.append(shape)
    check_sums(work)


def check_solver_work(work, size):
    """A Solver delivers only its own sum and answer for each question."""
    check_list(work, size, {"sum", "answer"})
    check_sums(work)
