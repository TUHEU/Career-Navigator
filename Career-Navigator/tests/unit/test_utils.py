import pytest

from backend import utils
from backend.store import store
from tests.conftest import user_by_email

pytestmark = pytest.mark.unit


def test_norm_removes_accents_and_case():
    assert utils.norm("Yaoundé  CAMEROUN!") == "yaounde cameroun"
    assert utils.norm("C#") == "c#" and utils.norm("Node.js") == "node.js"


def test_skill_ids_dedupes_and_ignores_unknown():
    assert utils.skill_ids(["Python", "PYTHON", "no such skill"]) == ["python"]
    assert "react" in utils.skill_ids(["React"])


def test_clean_list_splits_dedupes_and_limits():
    assert utils.clean_list("a, b ;a\nc") == ["a", "b", "c"]
    assert len(utils.clean_list([str(i) for i in range(100)], limit=10)) == 10


def test_total_years_counts_current_job_until_today():
    from datetime import date
    y = date.today().year
    assert utils.total_years({"experience": [{"start": str(y - 3), "end": "", "current": True}, {"start": "2019", "end": "2020"}]}) == 4.0
    assert utils.total_years({"experience": [{"start": "x", "end": "y"}]}) == 0


@pytest.mark.parametrize("edu,expected", [([{"degree": "Master", "field": "CS"}], "master"), ([{"degree": "Bachelor"}], "bachelor"), ([{"degree": "BTS"}], "bachelor"), ([], "secondary")])
def test_education_level(edu, expected):
    assert utils.education_level({"education": edu}) == expected


def test_job_match_scores_overlap_and_lists_gaps():
    job = {"skills": ["Python", "SQL", "Docker"], "nice_skills": ["Git"], "min_years": 0}
    full = utils.job_match({"skills": ["Python", "SQL", "Docker", "Git"]}, job)
    part = utils.job_match({"skills": ["Python"]}, job)
    none = utils.job_match({"skills": []}, job)
    assert full["score"] > part["score"] > none["score"]
    assert part["matched"] == ["Python"] and part["missing"] == ["SQL", "Docker"] and full["level"] == "Strong"


def test_job_match_penalises_missing_experience_and_rewards_verified_skills():
    job = {"skills": ["Python"], "nice_skills": [], "min_years": 5}
    base = utils.job_match({"skills": ["Python"]}, job)["score"]
    assert base < 100
    boosted = utils.job_match({"skills": ["Python"], "verified_skills": [{"skill": "Python"}]}, {**job, "min_years": 0})
    assert boosted["verified"] == ["Python"] and boosted["score"] == 100


def test_job_match_uses_prerequisite_closure():
    # knowing React implies JavaScript in the skill graph
    assert utils.job_match({"skills": ["React"]}, {"skills": ["JavaScript"], "nice_skills": [], "min_years": 0})["matched"] == ["JavaScript"]


def test_completeness_rewards_a_full_profile():
    amina, empty = user_by_email("amina.demo@career.navigator"), {"role": "job seeker", "profile": {}}
    assert utils.completeness(amina)["percent"] > 80
    assert utils.completeness(empty)["percent"] == 0 and "skills" in utils.completeness(empty)["todo"]


def test_public_and_safe_user_never_leak_secrets():
    u = user_by_email("amina.demo@career.navigator")
    assert "password_hash" not in utils.safe_user(u) and "email" not in utils.public_user(u)
    assert "verification_code" not in utils.safe_user(u)
