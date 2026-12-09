import io
import uuid
from datetime import datetime, timedelta
from docx import Document
from fastapi.testclient import TestClient

from app.main import app


def _make_docx(lines: list[str]) -> bytes:
    doc = Document()
    for ln in lines:
        doc.add_paragraph(ln)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _create_manager_id(client: TestClient) -> str:
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Schedule Manager",
            "email": f"mgr.{uuid.uuid4().hex[:6]}@example.com",
            "password": "StrongPass1",
            "role": "manager",
        },
    )
    return reg.json()["user"]["user_id"]


def test_username_and_email_login_with_sqlite():
    with TestClient(app) as client:
        mgr_id = _create_manager_id(client)
        uname = f"dev_{uuid.uuid4().hex[:6]}"
        email = f"{uname}@example.com"
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Jordan Lee",
                "username": uname,
                "email": email,
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        assert reg.status_code == 200
        assert reg.json()["user"]["username"] == uname

        # Login with username
        ok_u = client.post("/api/auth/login", json={"email": uname, "password": "StrongPass1"})
        assert ok_u.status_code == 200

        # Login with email
        ok_e = client.post("/api/auth/login", json={"email": email, "password": "StrongPass1"})
        assert ok_e.status_code == 200

        # Wrong password rejected
        bad = client.post("/api/auth/login", json={"email": uname, "password": "WrongPass1"})
        assert bad.status_code == 401

        # Auth status endpoint reports users exist
        st = client.get("/api/auth/status")
        assert st.status_code == 200
        assert st.json()["has_users"] is True

        # Uploading a JD is dynamic per active session; fresh Sign In clears stale session JDs
        h1 = {"Authorization": f"Bearer {ok_e.json()['access_token']}"}
        client.post(
            "/api/account/ingest",
            headers=h1,
            json={"account_name": "Session JD", "tech_stack": ["Python"]},
        )
        assert len(client.get("/api/demo/state", headers=h1).json()["accounts"]) == 1

        ok_relogin = client.post("/api/auth/login", json={"email": email, "password": "StrongPass1"})
        h2 = {"Authorization": f"Bearer {ok_relogin.json()['access_token']}"}
        assert client.get("/api/demo/state", headers=h2).json()["accounts"] == []


def test_unrelated_documents_rejected_for_jd_and_resume():
    with TestClient(app) as client:
        mgr_id = _create_manager_id(client)
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Doc Checker",
                "email": f"doc.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Invoice uploaded as JD -> 400
        invoice = _make_docx(["Invoice #1042", "Bill To: Acme Corp", "Subtotal: $500.00", "Amount Due: $550.00"])
        bad_jd = client.post(
            "/api/account/ingest-file",
            headers=headers,
            data={"account_name": "Bad Doc"},
            files={"file": ("invoice.docx", invoice, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert bad_jd.status_code == 400
        assert "unrelated document" in bad_jd.json()["detail"].lower()

        # Random non-resume essay uploaded as Resume -> 400
        recipe = _make_docx(["Chocolate Cake Recipe", "Ingredients: 2 cups flour, 1 cup sugar, preheat oven to 350F."])
        bad_res = client.post(
            "/api/associate/profile-file",
            headers=headers,
            data={"account_id": ""},
            files={"file": ("recipe.docx", recipe, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert bad_res.status_code == 400

        # College marksheet containing Python / Java / SQL subjects uploaded as JD -> 400
        marksheet = _make_docx(
            [
                "UNIVERSITY STATEMENT OF MARKS - SEMESTER IV",
                "Roll No: 21CS045   SGPA: 8.65   CGPA: 8.40",
                "CS401 Python Programming - Marks Obtained: 88 / 100 - Grade: A+",
                "CS402 Java & Database SQL - Marks Obtained: 82 / 100 - Result: PASS",
                "Controller of Examinations",
            ]
        )
        bad_marksheet_jd = client.post(
            "/api/account/ingest-file",
            headers=headers,
            data={"account_name": "Marksheet Test"},
            files={"file": ("marksheet.docx", marksheet, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert bad_marksheet_jd.status_code == 400
        assert "marksheet" in bad_marksheet_jd.json()["detail"].lower()

        # Same college marksheet uploaded as Resume -> 400
        bad_marksheet_res = client.post(
            "/api/associate/profile-file",
            headers=headers,
            data={"account_id": ""},
            files={"file": ("marksheet.docx", marksheet, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert bad_marksheet_res.status_code == 400
        assert "marksheet" in bad_marksheet_res.json()["detail"].lower()

        # Incomplete JD missing Company & Role -> 400
        incomplete_jd = _make_docx(["We want someone who knows Python and React for our project."])
        bad_incomplete_jd = client.post(
            "/api/account/ingest-file",
            headers=headers,
            data={"account_name": "Test"},
            files={"file": ("weak_jd.docx", incomplete_jd, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert bad_incomplete_jd.status_code == 400
        assert "account digital twin agent" in bad_incomplete_jd.json()["detail"].lower()

        # Incomplete Resume missing Education & Objective -> 400
        incomplete_res = _make_docx(["Alex Developer", "Skills: Python, React, Docker, SQL, Java, Spring Boot."])
        bad_incomplete_res = client.post(
            "/api/associate/profile-file",
            headers=headers,
            data={"account_id": ""},
            files={"file": ("weak_res.docx", incomplete_res, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
        assert bad_incomplete_res.status_code == 400
        assert "education" in bad_incomplete_res.json()["detail"].lower()


def test_20_day_schedule_slot_booking_proctoring_and_notifications():
    with TestClient(app) as client:
        mgr_id = _create_manager_id(client)
        reg = client.post(
            "/api/auth/register",
            json={
                "name": "Maya Chen",
                "email": f"maya.{uuid.uuid4().hex[:6]}@example.com",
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
                "account_name": "Internal Cloud Team",
                "tech_stack": ["Python", "Spring Security JWT", "Async Concurrency"],
                "jd_requirements": ["Build secure Python and async services"],
            },
        ).json()

        # Custom N-day schedule (e.g., 12 days input by user)
        sched_resp = client.post(
            "/api/schedule/generate",
            headers=headers,
            json={"account_id": acc["account_id"], "days": 12, "daily_minutes": 45},
        )
        assert sched_resp.status_code == 200
        sched = sched_resp.json()
        assert sched["total_days"] == 12
        assert len(sched["plan"]) == 12
        assert sched["plan"][0]["status"] == "today"

        # Before submitting any assessment, Readiness Score MUST be 0.0
        dash_before = client.get(f"/api/readiness/{assoc_id}", headers=headers).json()
        assert dash_before["acps_score"] == 0.0

        # Proctoring camera frame check: dark/covered frame flagged, bright frame cleared
        from PIL import Image
        import base64

        dark_buf = io.BytesIO()
        Image.new("RGB", (120, 90), (0, 0, 0)).save(dark_buf, format="JPEG")
        dark_b64 = base64.b64encode(dark_buf.getvalue()).decode("ascii")
        dark_res = client.post("/api/proctor/analyze-frame", headers=headers, json={"image_base64": dark_b64}).json()
        assert dark_res["camera_covered"] is True
        assert dark_res["status"] == "VIOLATION"

        bright_img = Image.new("RGB", (120, 90), (140, 160, 180))
        for x in range(0, 60):
            for y in range(0, 45):
                bright_img.putpixel((x, y), (40, 60, 80))
        bright_buf = io.BytesIO()
        bright_img.save(bright_buf, format="JPEG")
        bright_b64 = base64.b64encode(bright_buf.getvalue()).decode("ascii")
        bright_res = client.post("/api/proctor/analyze-frame", headers=headers, json={"image_base64": bright_b64}).json()
        assert bright_res["camera_covered"] is False
        assert bright_res["status"] == "CLEAR"

        # Book an interview slot for tomorrow
        tomorrow = (datetime.now().astimezone().date() + timedelta(days=1)).isoformat()
        avail = client.get(f"/api/slots/available?date={tomorrow}", headers=headers).json()
        chosen_time = avail["slots"][0]["time"]

        booked = client.post(
            "/api/slots/book",
            headers=headers,
            json={
                "account_id": acc["account_id"],
                "slot_date": tomorrow,
                "slot_time": chosen_time,
                "panel_type": "Internal Technical Panel",
            },
        )
        assert booked.status_code == 200
        slot_id = booked.json()["slot_id"]
        assert booked.json()["can_launch"] is False
        assert "left" in booked.json()["time_left_label"].lower()

        # Attempting to launch tomorrow's slot now is blocked (403) with time-left warning
        early_launch = client.post(f"/api/slots/{slot_id}/launch", headers=headers)
        assert early_launch.status_code == 403
        assert "left until your slot" in early_launch.json()["detail"].lower()

        # Double booking same slot fails cleanly
        dup = client.post(
            "/api/slots/book",
            headers=headers,
            json={"account_id": acc["account_id"], "slot_date": tomorrow, "slot_time": chosen_time},
        )
        assert dup.status_code == 400

        # Proctored End-of-Day Assessment for Day 1
        day1_skill = sched["plan"][0]["skill_topic"]
        cap = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc["account_id"], "target_skill": day1_skill},
        ).json()
        kata = cap["coding_kata"]

        eval_res = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc["account_id"],
                "skill_topic": day1_skill,
                "question": kata["interview_question"],
                "candidate_answer": kata["sample_strong_answer"],
                "code": kata["sample_strong_code"],
                "language": kata["language"],
                "test_cases": kata["test_cases"],
                "schedule_day": 1,
                "proctoring": {
                    "enabled": True,
                    "camera_active": True,
                    "tab_switches": 0,
                    "paste_events": 0,
                    "duration_seconds": 420,
                    "integrity_score": 100.0,
                },
            },
        )
        assert eval_res.status_code == 200
        assert eval_res.json()["proctoring"]["enabled"] is True

        # Verify schedule Day 1 marked completed with score
        sched_after = client.get("/api/schedule/me", headers=headers).json()
        assert sched_after["plan"][0]["assessment_completed"] is True
        assert sched_after["completed_days"] >= 1

        # Verify Notifications include today's plan, slot, countdown, and score
        notifs = client.get("/api/notifications/me", headers=headers).json()
        categories = {n["category"] for n in notifs}
        assert "slot" in categories
        assert "score" in categories
        assert "assessment" in categories

        # Cancel slot cleanup
        assert client.delete(f"/api/slots/{slot_id}", headers=headers).status_code == 200


def test_focus_module_elai_and_authenticated_mcq_quiz():
    with TestClient(app) as client:
        mgr_id = _create_manager_id(client)
        # User A registers
        reg_a = client.post(
            "/api/auth/register",
            json={
                "name": "User A",
                "email": f"usera.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}
        assoc_a = reg_a.json()["user"]["linked_associate_id"]

        # User B registers (to verify MCQ submission authorization check)
        reg_b = client.post(
            "/api/auth/register",
            json={
                "name": "User B",
                "email": f"userb.{uuid.uuid4().hex[:6]}@example.com",
                "password": "StrongPass1",
                "role": "associate",
                "manager_id": mgr_id,
            },
        )
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        acc = client.post(
            "/api/account/ingest",
            headers=headers_a,
            json={"account_name": "Python Team", "tech_stack": ["Python", "React"]},
        ).json()

        # Clicking Module 1 triggers ELAI focused on that module
        cap = client.post(
            "/api/prep/elai",
            headers=headers_a,
            json={
                "associate_id": assoc_a,
                "account_id": acc["account_id"],
                "target_skill": "Python",
                "focus_module": "Module 1: Advanced Python Optimization & Edge Cases",
            },
        ).json()
        assert cap["focus_module"] == "Module 1: Advanced Python Optimization & Edge Cases"
        assert "Module 1: Advanced Python Optimization & Edge Cases" in cap["concepts"][0]["title"]

        # Unauthenticated MCQ request rejected (401)
        assert (
            client.post(
                "/api/mcq/generate",
                json={"associate_id": assoc_a, "account_id": acc["account_id"], "skill_topic": "Python", "num_questions": 6},
            ).status_code
            == 401
        )

        # Authenticated MCQ generate (6 questions, no correct_index leaked in response)
        qz_resp = client.post(
            "/api/mcq/generate",
            headers=headers_a,
            json={"associate_id": assoc_a, "account_id": acc["account_id"], "skill_topic": "Python", "num_questions": 6},
        )
        assert qz_resp.status_code == 200
        qz = qz_resp.json()
        assert len(qz["questions"]) == 6
        assert "correct_index" not in qz["questions"][0]

        # User B cannot submit User A's quiz (403)
        answers = {q["question_id"]: 1 for q in qz["questions"]}
        forbid = client.post(
            "/api/mcq/submit",
            headers=headers_b,
            json={"quiz_id": qz["quiz_id"], "answers": answers},
        )
        assert forbid.status_code == 403

        # User A submits quiz -> graded + BKT updated
        sub = client.post(
            "/api/mcq/submit",
            headers=headers_a,
            json={"quiz_id": qz["quiz_id"], "answers": answers},
        )
        assert sub.status_code == 200
        sub_data = sub.json()
        assert sub_data["total_questions"] == 6
        assert sub_data["bkt_update"]["acps_score"] > 0
        assert len(sub_data["results"]) == 6
