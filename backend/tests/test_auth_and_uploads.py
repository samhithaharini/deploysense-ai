import io
import json
import uuid
from docx import Document
from fastapi.testclient import TestClient

from app.main import app


def _make_docx_bytes(lines: list[str]) -> bytes:
    doc = Document()
    for ln in lines:
        doc.add_paragraph(ln)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _create_manager(client: TestClient) -> tuple[str, dict]:
    mgr_reg = client.post(
        "/api/auth/register",
        json={
            "name": "Casey Patel",
            "email": f"mgr.{uuid.uuid4().hex[:6]}@example.com",
            "password": "StrongPass1",
            "role": "manager",
        },
    )
    assert mgr_reg.status_code == 200
    data = mgr_reg.json()
    return data["user"]["user_id"], {"Authorization": f"Bearer {data['access_token']}"}


def test_auth_password_policy_and_rbac_enforced():
    with TestClient(app) as client:
        assert client.get("/api/demo/state").status_code == 401

        mgr_id, mgr_headers = _create_manager(client)

        # Weak password rejected
        weak_reg = client.post(
            "/api/auth/register",
            json={
                "name": "Weak User",
                "email": f"weak.{uuid.uuid4().hex[:6]}@example.com",
                "password": "short",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        assert weak_reg.status_code == 422

        # Register strong associate under manager
        assoc_email = f"assoc.{uuid.uuid4().hex[:6]}@example.com"
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Taylor Jordan",
                "email": assoc_email,
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        assert reg.status_code == 200
        assoc_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        assoc_id = reg.json()["user"]["linked_associate_id"]

        # Associate cannot list users or approve deployment
        assert client.get("/api/auth/users", headers=assoc_headers).status_code == 403
        assert (
            client.post(
                f"/api/readiness/{assoc_id}/deploy",
                headers=assoc_headers,
                json={"approved": True},
            ).status_code
            == 403
        )

        # Assigned Manager CAN list users and approve deployment
        assert client.get("/api/auth/users", headers=mgr_headers).status_code == 200
        deploy_res = client.post(
            f"/api/readiness/{assoc_id}/deploy",
            headers=mgr_headers,
            json={"approved": True},
        )
        assert deploy_res.status_code == 200
        assert deploy_res.json()["deployment_approved"] is True


def test_profile_update_adds_new_skills_and_persists():
    with TestClient(app) as client:
        mgr_id, _ = _create_manager(client)
        email = f"learner.{uuid.uuid4().hex[:6]}@example.com"
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Sam Rivera",
                "email": email,
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        assert reg.status_code == 200
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        prof = client.get("/api/profile/me", headers=headers)
        assert prof.status_code == 200
        assert prof.json()["name"] == "Sam Rivera"
        assert prof.json()["skills"] == {}
        assert prof.json()["acps_score"] == 0.0

        state = client.get("/api/demo/state", headers=headers)
        assert state.status_code == 200
        assert state.json()["my_profile"]["current_skills"] == {}
        assert state.json()["my_profile"]["gaps"] == []

        # Two months later, user learns Kubernetes & Spring Security JWT and updates profile
        upd = client.put(
            "/api/profile/me",
            headers=headers,
            json={
                "name": "Sam Rivera",
                "role": "Senior Cloud Engineer",
                "experience_years": 4.5,
                "skills": {
                    "Python": 85,
                    "React": 80,
                    "Spring Security JWT": 88,
                    "Kubernetes": 82,
                },
                "resume_summary": "Learned Kubernetes and Spring Security JWT.",
            },
        )
        assert upd.status_code == 200
        data = upd.json()
        assert data["job_role"] == "Senior Cloud Engineer"
        assert data["skills"]["Kubernetes"] == 82
        assert data["skills"]["Spring Security JWT"] == 88


def test_dynamic_docx_jd_and_resume_upload():
    with TestClient(app) as client:
        mgr_id, _ = _create_manager(client)
        email = f"uploader.{uuid.uuid4().hex[:6]}@example.com"
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Alex Kim",
                "email": email,
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        jd_bytes = _make_docx_bytes(
            [
                "Company: Virtusa Technologies",
                "Role: Senior Microservices Software Engineer",
                "Required Skills: Must build Spring Boot services with Spring Security JWT and Kafka Event Streaming.",
                "Qualifications: Should implement React frontend components and REST APIs.",
            ]
        )
        jd_resp = client.post(
            "/api/account/ingest-file",
            headers=headers,
            data={"account_name": "Uploaded DOCX Role", "industry": "BFSI", "typed_skills": "Python"},
            files={"file": ("client_jd.docx", jd_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert jd_resp.status_code == 200
        acc_data = jd_resp.json()
        skill_names = [s["skill"] for s in acc_data["skill_rubric"]]
        assert "Spring Security JWT" in skill_names
        assert "Python" in skill_names
        assert len(acc_data["verification_notes"]) >= 2

        resume_bytes = _make_docx_bytes(
            [
                "Alex Kim",
                "Career Objective: Seeking a full-stack engineering role building scalable cloud services.",
                "Education: B.Tech in Computer Science, ABC University",
                "Experience: 4.5 years experience building React dashboards and Python APIs.",
                "Technical Skills: Python, React, Spring Boot, SQL",
            ]
        )
        res_resp = client.post(
            "/api/associate/profile-file",
            headers=headers,
            data={
                "account_id": acc_data["account_id"],
                "name": "Alex Kim",
                "role": "Full-Stack Engineer",
                "typed_skills_json": json.dumps({"React": 85}),
            },
            files={"file": ("alex_resume.docx", resume_bytes, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert res_resp.status_code == 200
        prof = res_resp.json()
        assert prof["name"] == "Alex Kim"
        assert prof["current_skills"]["React"] == 85
        assert "Python" in prof["current_skills"]
