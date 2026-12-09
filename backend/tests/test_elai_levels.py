import uuid
from fastapi.testclient import TestClient

from app.main import app


def _create_manager_id(client: TestClient) -> str:
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Test Manager",
            "email": f"mgr.{uuid.uuid4().hex[:6]}@example.com",
            "password": "StrongPass1",
            "role": "manager",
        },
    )
    return reg.json()["user"]["user_id"]


def test_elai_adapts_0_percent_intro_to_75_percent_advanced_with_6_plus_flashcards():
    with TestClient(app) as client:
        mgr_id = _create_manager_id(client)
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Level Tester",
                "email": f"level.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        assoc_id = reg.json()["user"]["linked_associate_id"]

        acc = client.post(
            "/api/account/ingest",
            headers=headers,
            json={
                "account_name": "Fullstack Role",
                "tech_stack": ["Python", "React"],
                "jd_requirements": ["Build Python APIs and React components"],
            },
        ).json()

        # 0% level on Python -> Introduction tier + 6+ flashcards
        client.put(
            "/api/profile/me",
            headers=headers,
            json={
                "name": "Level Tester",
                "role": "Trainee Engineer",
                "experience_years": 0.5,
                "skills": {"Python": 0, "React": 30},
                "account_id": acc["account_id"],
            },
        )
        py_intro = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc["account_id"], "target_skill": "Python"},
        ).json()
        assert py_intro["user_level_label"] == "Introduction"
        assert len(py_intro["flashcards"]) >= 6
        assert len(py_intro["concepts"]) >= 8

        # React Beginner kata runs in JS sandbox and passes >= 85% with strong answer
        react_beg = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc["account_id"], "target_skill": "React"},
        ).json()
        assert react_beg["user_level_label"] == "Beginner"
        assert len(react_beg["flashcards"]) >= 6
        assert react_beg["coding_kata"]["language"] == "javascript"

        eval_react = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc["account_id"],
                "skill_topic": "React",
                "question": react_beg["coding_kata"]["interview_question"],
                "candidate_answer": react_beg["coding_kata"]["sample_strong_answer"],
                "code": react_beg["coding_kata"]["sample_strong_code"],
                "language": "javascript",
                "test_cases": react_beg["coding_kata"]["test_cases"],
            },
        ).json()
        assert eval_react["sandbox_result"]["passed"] is True
        assert eval_react["meta_supervisor"]["consensus_score"] >= 85.0

        # Upgrade user to 75% on Python -> Advanced tier + 6+ flashcards
        client.put(
            "/api/profile/me",
            headers=headers,
            json={
                "name": "Level Tester",
                "role": "Senior Engineer",
                "experience_years": 5.0,
                "skills": {"Python": 75, "React": 85},
                "account_id": acc["account_id"],
            },
        )
        py_adv = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc["account_id"], "target_skill": "Python"},
        ).json()
        assert py_adv["user_level_label"] == "Advanced"
        assert len(py_adv["flashcards"]) >= 6
        assert len(py_adv["concepts"]) >= 8
        assert "TTLCache" in py_adv["coding_kata"]["starter_code"]


def test_module_1_and_module_2_generate_distinct_content_and_gemini_parser():
    from app.services.llm_client import _extract_gemini_text, _extract_json_from_text

    # Verify Gemini thought-part filtering and fenced JSON parsing
    sample_gemini_resp = {
        "candidates": [
            {
                "content": {
                    "parts": [
                        {"text": "Thinking about Python modules...", "thought": True},
                        {"text": "```json\n{\"concepts\": [{\"title\": \"T1\", \"explanation\": \"E1\"}]}\n```"},
                    ]
                }
            }
        ]
    }
    parsed = _extract_json_from_text(_extract_gemini_text(sample_gemini_resp))
    assert parsed["concepts"][0]["title"] == "T1"

    with TestClient(app) as client:
        mgr_id = _create_manager_id(client)
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Module Tester",
                "email": f"mod.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        assoc_id = reg.json()["user"]["linked_associate_id"]

        acc = client.post(
            "/api/account/ingest",
            headers=headers,
            json={"account_name": "Backend", "tech_stack": ["Python"]},
        ).json()

        m1 = client.post(
            "/api/prep/elai",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc["account_id"],
                "target_skill": "Python",
                "focus_module": "Module 1: Advanced Python Optimization & Edge Cases",
            },
        ).json()

        m2 = client.post(
            "/api/prep/elai",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc["account_id"],
                "target_skill": "Python",
                "focus_module": "Module 2: System-Level Hardening Kata",
            },
        ).json()

        assert len(m1["concepts"]) >= 8
        assert len(m2["concepts"]) >= 8
        # Module 1 and Module 2 lessons must be distinct
        assert m1["concepts"][1]["title"] != m2["concepts"][1]["title"]
        assert m1["flashcards"][0]["front"] != m2["flashcards"][0]["front"]
