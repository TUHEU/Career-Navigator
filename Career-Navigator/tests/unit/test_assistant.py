import pytest

from backend.ai import assistant
from backend.store import store
from tests.conftest import user_by_email

pytestmark = pytest.mark.unit


def ask(text, email="amina.demo@career.navigator"):
    return assistant.reply(user_by_email(email), text, [], store.data)


@pytest.mark.parametrize("text,fr", [("Bonjour, je cherche un stage", True), ("What career fits me?", False), ("Quel métier me convient ?", True)])
def test_language_detection(text, fr):
    assert assistant.is_french(text) is fr


def test_greeting_and_thanks():
    assert "Amina" in ask("hello")["reply"] and "welcome" in ask("thanks a lot")["reply"].lower()
    assert "Bonjour Amina" in ask("bonjour")["reply"]


def test_cv_advice_points_to_the_builder():
    out = ask("How do I improve my CV?")
    assert "one page" in out["reply"].lower() and {"resume", "studio"} <= {a["page"] for a in out["actions"]}


def test_learning_path_for_a_named_role():
    out = ask("How can I become a devops engineer?")
    assert "DevOps" in out["reply"] and any(a["page"] == "studio" for a in out["actions"])


def test_study_plan_uses_the_requested_weeks():
    assert "6 weeks" in ask("make me a study plan for 6 weeks")["reply"]


def test_job_search_lists_real_open_jobs():
    out = ask("find internships for me")
    titles = [j["title"] for j in store.data["jobs"]]
    assert any(t in out["reply"] for t in titles) and any(a["page"] == "jobs" for a in out["actions"])


def test_mentor_suggestions_come_from_the_directory():
    assert "Mireille" in ask("I need a mentor for backend")["reply"] or "Patrick" in ask("I need a mentor for python")["reply"]


def test_salary_is_never_invented():
    assert "won't guess" in ask("what salary should I expect?")["reply"] or "pas de statistiques" in ask("what salary should I expect?")["reply"]


def test_career_recommendation_needs_skills_then_lists_matches():
    amina = ask("which career fits my skills?")["reply"]
    assert "%" in amina
    store.data["users"][next(i for i, u in enumerate(store.data["users"]) if u["email"] == "amina.demo@career.navigator")]["profile"]["skills"] = []
    assert "skills" in ask("which career fits my skills?")["reply"].lower()


def test_off_topic_gets_a_polite_redirect_and_suggestions():
    out = ask("what is the capital of mars")
    assert "careers" in out["reply"].lower() and len(out["suggestions"]) == 3


def test_llm_answer_replaces_text_but_keeps_actions(monkeypatch):
    from backend.ai import llm
    store.data["settings"] = {"ai": {"provider": "auto", "openrouter_key": "sk-or-v1-TESTKEY0123456789"}}
    monkeypatch.setattr(llm, "complete", lambda *a, **k: "Model says hi")
    out = ask("How do I improve my CV?")
    assert out["reply"] == "Model says hi" and out["source"] == "openrouter" and out["actions"]
