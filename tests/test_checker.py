"""Does the checker read sums safely and blame the right side?"""

from fractions import Fraction

import pytest

from network.checker import Unreadable, compare, get_result, read_answer, read_sum
from tests.helpers import questions, solutions

GOOD = ("1/2 + 1/4", "3/4")
SAME = ("3/4 * 1", "6/8")  # another way to write the same answer
OTHER = ("1/2 + 1/3", "5/6")  # fits together, but a different answer
THIRD = ("1/2 + 1/5", "7/10")
BROKEN = ("1/2 + 1/4", "1/4")  # the sum does not give this answer


@pytest.mark.parametrize(
    "text, value",
    [
        ("3/4 - 1/3", Fraction(5, 12)),
        ("1/2 + 1/4 * 2", Fraction(1)),
        ("(1/2 + 1/4) * 2", Fraction(3, 2)),
        ("1 1/2 + 2 3/4", Fraction(17, 4)),
        ("6 ÷ 1/2", Fraction(12)),
        ("6 / 1/2", Fraction(12)),
        ("2 × 1/3 − 1/6", Fraction(1, 2)),
        ("1 - 1/3 - 1/4", Fraction(5, 12)),
        ("5", Fraction(5)),
    ],
)
def test_sums_are_worked_out_exactly(text, value):
    assert read_sum(text) == value


@pytest.mark.parametrize(
    "text",
    [
        "",
        "1/0",
        "1 / 0",
        "1/2 +",
        "+ 1/2",
        "(1/2",
        "1/2)",
        "1/2 1/2",
        "2 ** 9",
        "__import__('os')",
        "0.5",
        "one half",
        "1+" * 60 + "1",
        None,
        5,
    ],
)
def test_strange_sums_are_refused(text):
    with pytest.raises(Unreadable):
        read_sum(text)


def test_answer_must_be_one_plain_number():
    assert read_answer(" 1 1/4 ") == Fraction(5, 4)
    for text in ("3/4 - 1/3", "3/4 kg", "", "-1/2", "1/0", None):
        with pytest.raises(Unreadable):
            read_answer(text)


def judge(*sides):
    """Compare one question. Each side is a pair of sum and answer."""
    works = [questions([sides[0]])]
    for side in sides[1:]:
        works.append(solutions([side]))
    return compare(works)


def test_both_equal_passes():
    assert judge(GOOD, SAME) == {"wrong": [0, 0], "disputed": 0, "unconfirmed": 0}


def test_side_that_contradicts_itself_is_wrong():
    assert judge(BROKEN, GOOD) == {"wrong": [1, 0], "disputed": 0, "unconfirmed": 1}
    assert judge(GOOD, BROKEN) == {"wrong": [0, 1], "disputed": 0, "unconfirmed": 1}


def test_two_different_answers_are_a_dispute_and_nobody_is_blamed_yet():
    assert judge(GOOD, OTHER) == {"wrong": [0, 0], "disputed": 1, "unconfirmed": 1}


def test_second_solver_decides_a_dispute():
    assert judge(GOOD, OTHER, GOOD)["wrong"] == [0, 1, 0]
    assert judge(GOOD, OTHER, OTHER)["wrong"] == [1, 0, 0]
    assert judge(GOOD, SAME, OTHER)["wrong"] == [0, 0, 1]


def test_if_all_three_differ_nobody_is_blamed():
    assert judge(GOOD, OTHER, THIRD) == {
        "wrong": [0, 0, 0],
        "disputed": 1,
        "unconfirmed": 1,
    }


def test_results():
    assert get_result(0, 0) == "passed"
    assert get_result(0, 1) == "not confirmed"
    assert get_result(1, 0) == "honest mistake"
    assert get_result(1, 5) == "honest mistake"
    assert get_result(2, 0) == "false work"
    assert get_result(8, 0) == "false work"
