import uuid
from fastapi.testclient import TestClient

from app.main import app


def test_end_to_end_5_step_workflow():
    with TestClient(app) as client:
        health = client.get("/api/health")
        assert health.status_code == 200
        assert "accounts_count" in health.json()

        # Register & authenticate user cleanly
        email = f"mgr.{uuid.uuid4().hex[:6]}@example.com"
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Morgan Reid",
                "email": email,
                "password": "StrongPass1",
                "role": "delivery_manager",
            },
        )
        assert reg.status_code == 200
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Step 1: Ingest custom account
        acc_resp = client.post(
            "/api/account/ingest",
            headers=headers,
            json={
                "account_name": "Global Wealth Core API",
                "industry": "Wealth Management",
                "tech_stack": ["Python", "Async Concurrency", "React"],
                "jd_requirements": ["High-concurrency async settlement with bounded semaphores"],
            },
        )
        assert acc_resp.status_code == 200
        account_id = acc_resp.json()["account_id"]

        # Step 2: Profile associate delta
        prof_resp = client.post(
            "/api/associate/profile",
            headers=headers,
            json={
                "name": "Test Engineer",
                "role": "Backend Engineer",
                "experience_years": 4.0,
                "account_id": account_id,
                "current_skills": {"Python": 82, "Async Concurrency": 40, "React": 70},
                "resume_summary": "Python FastAPI developer",
                "git_commit_summary": ["feat: add FastAPI endpoint"],
            },
        )
        assert prof_resp.status_code == 200
        associate_id = prof_resp.json()["associate_id"]
        assert prof_resp.json()["gaps"][0]["skill"] == "Async Concurrency"

        # Step 3: ELAI capsule (verify starter_code is stub, sample_strong_code passes >= 85%)
        elai_resp = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": associate_id, "account_id": account_id, "target_skill": "Async Concurrency"},
        )
        assert elai_resp.status_code == 200
        kata = elai_resp.json()["coding_kata"]
        assert "TODO" in kata["starter_code"]
        assert len(kata["test_cases"]) >= 2

        # Step 4: Interview evaluation using strong demo answer & code -> must score >= 85%
        eval_resp = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": associate_id,
                "account_id": account_id,
                "skill_topic": "Async Concurrency",
                "question": kata["interview_question"],
                "candidate_answer": kata["sample_strong_answer"],
                "code": kata["sample_strong_code"],
                "language": "python",
                "test_cases": kata["test_cases"],
            },
        )
        assert eval_resp.status_code == 200
        ev_data = eval_resp.json()
        assert ev_data["sandbox_result"]["passed"] is True
        assert ev_data["meta_supervisor"]["consensus_score"] >= 85.0
        assert ev_data["meta_supervisor"]["decision"] == "PASS"

        # Step 5: Readiness dashboard & PDF Report
        dash_resp = client.get(f"/api/readiness/{associate_id}", headers=headers)
        assert dash_resp.status_code == 200
        assert dash_resp.json()["acps_score"] > 0

        pdf_resp = client.get(f"/api/readiness/{associate_id}/report.pdf", headers=headers)
        assert pdf_resp.status_code == 200
        assert pdf_resp.headers["content-type"] == "application/pdf"
        assert pdf_resp.content.startswith(b"%PDF-")
