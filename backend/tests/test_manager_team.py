import uuid
from fastapi.testclient import TestClient

from app.main import app


def test_mandatory_manager_and_manager_team_isolation_and_skill_verification():
    with TestClient(app) as client:
        # 1. Associate signup WITHOUT manager_id is rejected (mandatory 1 manager)
        bad_assoc = client.post(
            "/api/auth/register",
            json={
                "name": "Orphan Associate",
                "email": f"orphan.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "associate",
            },
        )
        assert bad_assoc.status_code == 400
        assert "manager" in bad_assoc.json()["detail"].lower()

        # 2. Register Manager A and Manager B
        mgr_a = client.post(
            "/api/auth/register",
            json={
                "name": "Manager Alpha",
                "email": f"mgr_a.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "manager",
            },
        )
        assert mgr_a.status_code == 200
        mgr_a_id = mgr_a.json()["user"]["user_id"]
        mgr_a_headers = {"Authorization": f"Bearer {mgr_a.json()['access_token']}"}

        mgr_b = client.post(
            "/api/auth/register",
            json={
                "name": "Manager Beta",
                "email": f"mgr_b.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "manager",
            },
        )
        assert mgr_b.status_code == 200
        mgr_b_headers = {"Authorization": f"Bearer {mgr_b.json()['access_token']}"}

        # Public manager directory lists both managers
        mgr_list = client.get("/api/auth/managers")
        assert mgr_list.status_code == 200
        mgr_ids = {m["user_id"] for m in mgr_list.json()}
        assert mgr_a_id in mgr_ids

        # 3. Manager A adds 1 employee under Manager Alpha
        emp_email = f"emp_a.{uuid.uuid4().hex[:6]}@example.com"
        add_emp = client.post(
            "/api/manager/employees",
            headers=mgr_a_headers,
            json={
                "name": "Priya Nair",
                "email": emp_email,
                "password": "StrongPass1",
                "job_role": "Fullstack Engineer",
                "experience_years": 3.0,
                "skills": {"Python": 80, "React": 70},
            },
        )
        assert add_emp.status_code == 200
        emp_user = add_emp.json()
        assert emp_user["manager_id"] == mgr_a_id
        emp_assoc_id = emp_user["linked_associate_id"]

        # 4. Manager A sees exactly that 1 employee and can open their readiness dashboard
        team_a = client.get("/api/manager/employees", headers=mgr_a_headers)
        assert team_a.status_code == 200
        employees_a = team_a.json()["employees"]
        assert len(employees_a) == 1
        assert employees_a[0]["associate_id"] == emp_assoc_id
        assert employees_a[0]["skills"]["Python"] == 80

        dash_a = client.get(f"/api/manager/employees/{emp_assoc_id}/readiness", headers=mgr_a_headers)
        assert dash_a.status_code == 200
        assert dash_a.json()["associate_name"] == "Priya Nair"
        assert dash_a.json()["manager_name"] == "Manager Alpha"
        assert dash_a.json()["last_updated_at"] is not None

        # 5. Manager B does NOT see Manager A's employee and gets 403 on readiness/verify
        team_b = client.get("/api/manager/employees", headers=mgr_b_headers)
        assert team_b.status_code == 200
        assert team_b.json()["employees"] == []

        forbidden_dash = client.get(
            f"/api/manager/employees/{emp_assoc_id}/readiness", headers=mgr_b_headers
        )
        assert forbidden_dash.status_code == 403

        forbidden_verify = client.post(
            f"/api/manager/employees/{emp_assoc_id}/verify-skill",
            headers=mgr_b_headers,
            json={"skill_name": "Python", "verified_level": 80, "approved": True},
        )
        assert forbidden_verify.status_code == 403

        # 6. Employee logs in, updates profile with a new skill ("Docker": 85), and Manager A verifies it
        emp_login = client.post(
            "/api/auth/login",
            json={"email": emp_email, "password": "StrongPass1"},
        )
        assert emp_login.status_code == 200
        emp_headers = {"Authorization": f"Bearer {emp_login.json()['access_token']}"}

        prof_upd = client.put(
            "/api/profile/me",
            headers=emp_headers,
            json={
                "name": "Priya Nair",
                "role": "Fullstack Engineer",
                "experience_years": 3.0,
                "skills": {"Python": 80, "React": 70, "Docker": 85},
            },
        )
        assert prof_upd.status_code == 200
        assert prof_upd.json()["manager_name"] == "Manager Alpha"

        verify_res = client.post(
            f"/api/manager/employees/{emp_assoc_id}/verify-skill",
            headers=mgr_a_headers,
            json={
                "skill_name": "Docker",
                "verified_level": 85,
                "approved": True,
                "notes": "Verified via container deployment review",
            },
        )
        assert verify_res.status_code == 200
        assert verify_res.json()["status"] == "Verified"
        assert verify_res.json()["manager_name"] == "Manager Alpha"

        # Employee's profile & readiness dashboard reflect the verification + manager details + notification
        emp_prof = client.get("/api/profile/me", headers=emp_headers).json()
        assert emp_prof["manager_name"] == "Manager Alpha"
        assert emp_prof["manager_email"].startswith("mgr_a.")
        assert any(
            v["skill_name"] == "Docker" and v["status"] == "Verified"
            for v in emp_prof["verified_skills"]
        )
        emp_notifs = client.get("/api/notifications/me", headers=emp_headers).json()
        assert any("Docker" in n["title"] and "Verified" in n["title"] for n in emp_notifs)

        # 7. Manager B can select and assign an existing associate user to their team
        avail_b = client.get("/api/manager/available-associates", headers=mgr_b_headers)
        assert avail_b.status_code == 200
        avail_ids = {u["user_id"]: u for u in avail_b.json()["associates"]}
        assert emp_user["user_id"] in avail_ids
        assert avail_ids[emp_user["user_id"]]["current_manager_name"] == "Manager Alpha"

        reassign = client.post(
            "/api/manager/employees/assign",
            headers=mgr_b_headers,
            json={"user_id": emp_user["user_id"]},
        )
        assert reassign.status_code == 200
        team_b_after = client.get("/api/manager/employees", headers=mgr_b_headers).json()["employees"]
        assert any(e["associate_id"] == emp_assoc_id for e in team_b_after)
        emp_prof_after = client.get("/api/profile/me", headers=emp_headers).json()
        assert emp_prof_after["manager_name"] == "Manager Beta"
        assert emp_prof_after["manager_email"].startswith("mgr_b.")
