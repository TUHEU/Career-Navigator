import pytest

from backend.ai.quizbank import BANK

pytestmark = pytest.mark.unit


def test_bank_has_expected_skills():
    assert {"Python", "SQL", "JavaScript", "React", "Git", "Docker", "HTML & CSS", "Linux"} <= set(BANK)


@pytest.mark.parametrize("skill", sorted(BANK))
def test_every_question_is_well_formed(skill):
    questions = BANK[skill]
    assert len(questions) >= 5
    assert len({q for q, _, _ in questions}) == len(questions), "duplicate question"
    for q, options, correct in questions:
        assert q.strip() and 2 <= len(options) <= 5 and len(set(options)) == len(options)
        assert 0 <= correct < len(options)
