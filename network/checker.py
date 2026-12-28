"""Checks the maths. Uses exact fractions and never runs text as code (no eval)."""

import re
from fractions import Fraction

MAX_LENGTH = 100

# A number is "1 3/4", "3/4" or "3"
NUMBER = r"[0-9]+ +[0-9]+/[0-9]+|[0-9]+/[0-9]+|[0-9]+"
TOKEN = re.compile(rf"\s*({NUMBER}|[-+*/()])")
OTHER_SIGNS = {"×": "*", "x": "*", "÷": "/", "−": "-", "–": "-"}


class Unreadable(Exception):
    """This text is not a sum we can read."""


# ---- reading a sum, like "3/4 - 1/3" ---------------------------------------


def read_answer(text):
    """Read one plain number. A sum is not allowed here."""
    if not isinstance(text, str) or len(text) > MAX_LENGTH:
        raise Unreadable("not a short text")
    text = text.strip()
    if not re.fullmatch(NUMBER, text):
        raise Unreadable("not a plain number")
    return to_fraction(text)


def read_sum(text):
    """Work out a sum with + - * / and brackets."""
    tokens = split_sum(text)
    total = read_plus_minus(tokens)
    if tokens:
        raise Unreadable("something is left over at the end")
    return total


def split_sum(text):
    """Cut "3/4 - 1/3" into ["3/4", "-", "1/3"]."""
    if not isinstance(text, str) or len(text) > MAX_LENGTH:
        raise Unreadable("not a short text")
    for sign in OTHER_SIGNS:
        text = text.replace(sign, OTHER_SIGNS[sign])
    text = text.strip()

    tokens = []
    position = 0
    while position < len(text):
        match = TOKEN.match(text, position)
        if match is None:
            raise Unreadable("strange character")
        tokens.append(match.group(1))
        position = match.end()
    return tokens


def read_plus_minus(tokens):
    """Add and subtract, after the parts with * and / are done."""
    total = read_times_divide(tokens)
    while tokens and tokens[0] in ("+", "-"):
        sign = tokens.pop(0)
        value = read_times_divide(tokens)
        if sign == "+":
            total = total + value
        else:
            total = total - value
    return total


def read_times_divide(tokens):
    total = read_value(tokens)
    while tokens and tokens[0] in ("*", "/"):
        sign = tokens.pop(0)
        value = read_value(tokens)
        if sign == "*":
            total = total * value
        elif value == 0:
            raise Unreadable("divides by zero")
        else:
            total = total / value
    return total


def read_value(tokens):
    """Read one number, or a whole sum inside brackets."""
    if not tokens:
        raise Unreadable("the sum stops too early")
    token = tokens.pop(0)
    if token == "(":
        total = read_plus_minus(tokens)
        if not tokens or tokens.pop(0) != ")":
            raise Unreadable("a bracket is not closed")
        return total
    if not token[0].isdigit():
        raise Unreadable("a number is missing")
    return to_fraction(token)


def to_fraction(text):
    """Turn "1 3/4" into the exact number 7/4."""
    total = Fraction(0)
    for part in text.split():
        try:
            total = total + Fraction(part)
        except ZeroDivisionError:
            raise Unreadable("divides by zero") from None
    return total


# ---- comparing both sides --------------------------------------------------


def judge_question(sides):
    """Compare what each side says about one question.

    sides is a list like [{"sum": "1/2 + 1/4", "answer": "3/4"}, ...].
    Side 0 is the Writer, the others are Solvers.
    Returns the wrong sides, the agreed answer (or None), and if there is a dispute.
    """
    wrong = []
    answers = {}  # side number -> answer, only for sides that agree with themselves

    for number in range(len(sides)):
        answer = read_answer(sides[number]["answer"])
        if read_sum(sides[number]["sum"]) == answer:
            answers[number] = answer
        else:
            wrong.append(number)

    agreed = most_said(list(answers.values()))
    if agreed is not None:
        for number in answers:
            if answers[number] != agreed:
                wrong.append(number)  # outvoted

    disputed = agreed is None and len(answers) >= 2
    return {"wrong": wrong, "agreed": agreed, "disputed": disputed}


def most_said(answers):
    """The answer at least two sides gave, or None."""
    for answer in answers:
        if answers.count(answer) >= 2:
            return answer
    return None


def compare(works):
    """Compare whole worksheets. works[0] is the Writer's, the rest are Solvers'."""
    wrong_counts = [0] * len(works)
    disputed = 0
    unconfirmed = 0  # questions where no two sides gave the same answer

    for question in range(len(works[0])):
        sides = []
        for work in works:
            sides.append(work[question])
        verdict = judge_question(sides)

        for number in verdict["wrong"]:
            wrong_counts[number] += 1
        if verdict["disputed"]:
            disputed += 1
        if verdict["agreed"] is None:
            unconfirmed += 1

    return {"wrong": wrong_counts, "disputed": disputed, "unconfirmed": unconfirmed}


def get_result(wrong, unconfirmed):
    """Turn the number of wrong questions into the result of a job."""
    if wrong >= 2:
        return "false work"
    if wrong == 1:
        return "honest mistake"
    if unconfirmed > 0:
        return "not confirmed"  # nobody is blamed, but nothing is proven either
    return "passed"
