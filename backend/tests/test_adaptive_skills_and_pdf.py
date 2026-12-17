import io
import uuid
from fastapi.testclient import TestClient
from pypdf import PdfReader

from app.main import app


def _setup_associate(client: TestClient) -> tuple[dict, str]:
    mgr = client.post(
        "/api/auth/register",
        json={
            "name": "Adaptive Manager",
            "email": f"adpmgr.{uuid.uuid4().hex[:6]}@example.com",
            "password": "StrongPass1",
            "role": "manager",
        },
    )
    mgr_id = mgr.json()["user"]["user_id"]
    reg = client.post(
        "/api/auth/register",
        json={
            "name": "Adaptive Dev",
            "email": f"adpdev.{uuid.uuid4().hex[:6]}@example.com",
            "password": "StrongPass1",
            "role": "associate",
            "manager_id": mgr_id,
        },
    )
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}, reg.json()["user"]["linked_associate_id"]


def test_skill_adaptive_environments_java_git_dataviz_sql_noncoding():
    with TestClient(app) as client:
        headers, assoc_id = _setup_associate(client)

        acc = client.post(
            "/api/account/ingest",
            headers=headers,
            json={
                "account_name": "Polyglot Platform Role",
                "tech_stack": ["Java", "Git & GitHub", "Data Visualization", "SQL & Databases", "Agile & Scrum"],
                "jd_requirements": ["Java services, Git PR workflows, Matplotlib/Seaborn charts, SQL queries, Agile delivery"],
            },
        ).json()
        acc_id = acc["account_id"]

        client.put(
            "/api/profile/me",
            headers=headers,
            json={
                "name": "Adaptive Dev",
                "role": "Engineer",
                "skills": {"Java": 55, "Git & GitHub": 60, "Data Visualization": 65, "SQL & Databases": 60, "Agile & Scrum": 50},
                "account_id": acc_id,
            },
        )

        # 1. Java skill -> opens Java environment & passes javac/java sandbox >= 85%
        java_cap = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc_id, "target_skill": "Java"},
        ).json()
        java_kata = java_cap["coding_kata"]
        assert java_kata["language"] == "java"
        assert "public class Solution" in java_kata["starter_code"]
        java_eval = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc_id,
                "skill_topic": "Java",
                "question": java_kata["interview_question"],
                "candidate_answer": java_kata["sample_strong_answer"],
                "code": java_kata["sample_strong_code"],
                "language": java_kata["language"],
                "test_cases": java_kata["test_cases"],
            },
        ).json()
        assert java_eval["sandbox_result"]["passed"] is True
        assert java_eval["meta_supervisor"]["consensus_score"] >= 85.0

        # 2. Git & GitHub skill -> adapts to git CLI commands
        git_cap = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc_id, "target_skill": "Git & GitHub"},
        ).json()
        git_kata = git_cap["coding_kata"]
        assert git_kata["language"] == "git"
        git_eval = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc_id,
                "skill_topic": "Git & GitHub",
                "question": git_kata["interview_question"],
                "candidate_answer": git_kata["sample_strong_answer"],
                "code": git_kata["sample_strong_code"],
                "language": git_kata["language"],
                "test_cases": git_kata["test_cases"],
            },
        ).json()
        assert git_eval["sandbox_result"]["passed"] is True
        assert git_eval["meta_supervisor"]["consensus_score"] >= 85.0

        # 3. Data Visualization skill -> Python matplotlib.pyplot + seaborn environment
        viz_cap = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc_id, "target_skill": "Data Visualization"},
        ).json()
        viz_kata = viz_cap["coding_kata"]
        assert viz_kata["language"] == "python"
        assert "matplotlib.pyplot" in viz_kata["starter_code"]
        assert "seaborn" in viz_kata["starter_code"]
        viz_eval = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc_id,
                "skill_topic": "Data Visualization",
                "question": viz_kata["interview_question"],
                "candidate_answer": viz_kata["sample_strong_answer"],
                "code": viz_kata["sample_strong_code"],
                "language": "python",
                "test_cases": viz_kata["test_cases"],
            },
        ).json()
        assert viz_eval["sandbox_result"]["passed"] is True
        assert viz_eval["meta_supervisor"]["consensus_score"] >= 85.0

        # 4. SQL skill -> SQL sandbox
        sql_cap = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc_id, "target_skill": "SQL & Databases"},
        ).json()
        sql_kata = sql_cap["coding_kata"]
        assert sql_kata["language"] == "sql"
        sql_eval = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc_id,
                "skill_topic": "SQL & Databases",
                "question": sql_kata["interview_question"],
                "candidate_answer": sql_kata["sample_strong_answer"],
                "code": sql_kata["sample_strong_code"],
                "language": "sql",
                "test_cases": sql_kata["test_cases"],
            },
        ).json()
        assert sql_eval["sandbox_result"]["passed"] is True
        assert sql_eval["meta_supervisor"]["consensus_score"] >= 85.0

        # 5. Non-Coding skill (Agile & Scrum) -> no coding test required, strong answer passes >= 85%
        nc_cap = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": acc_id, "target_skill": "Agile & Scrum"},
        ).json()
        nc_kata = nc_cap["coding_kata"]
        assert nc_kata["language"] == "non_coding"
        assert nc_kata["test_cases"] == []
        nc_eval = client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": acc_id,
                "skill_topic": "Agile & Scrum",
                "question": nc_kata["interview_question"],
                "candidate_answer": nc_kata["sample_strong_answer"],
                "code": "",
                "language": "non_coding",
                "test_cases": [],
            },
        ).json()
        assert nc_eval["sandbox_result"]["passed"] is True
        assert nc_eval["meta_supervisor"]["consensus_score"] >= 85.0
        assert nc_eval["meta_supervisor"]["decision"] == "PASS"


def test_readiness_report_and_pdf_only_include_active_jd_skills():
    with TestClient(app) as client:
        headers, assoc_id = _setup_associate(client)

        # Old session / old JD evaluated on Kafka Event Streaming
        old_acc = client.post(
            "/api/account/ingest",
            headers=headers,
            json={"account_name": "Old Messaging Role", "tech_stack": ["Kafka Event Streaming"]},
        ).json()
        client.put(
            "/api/profile/me",
            headers=headers,
            json={
                "name": "Adaptive Dev",
                "role": "Engineer",
                "skills": {"Kafka Event Streaming": 70, "Java": 65, "Agile & Scrum": 60},
                "account_id": old_acc["account_id"],
            },
        )
        old_cap = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": old_acc["account_id"], "target_skill": "Kafka Event Streaming"},
        ).json()["coding_kata"]
        client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": old_acc["account_id"],
                "skill_topic": "Kafka Event Streaming",
                "question": old_cap["interview_question"],
                "candidate_answer": old_cap["sample_strong_answer"],
                "code": old_cap["sample_strong_code"],
                "language": old_cap["language"],
                "test_cases": old_cap["test_cases"],
            },
        )

        # New active JD has ONLY Java and Agile & Scrum (NOT Kafka)
        new_acc = client.post(
            "/api/account/ingest",
            headers=headers,
            json={"account_name": "Java Agile Delivery Role", "tech_stack": ["Java", "Agile & Scrum"]},
        ).json()
        new_acc_id = new_acc["account_id"]
        client.put(
            "/api/profile/me",
            headers=headers,
            json={
                "name": "Adaptive Dev",
                "role": "Engineer",
                "skills": {"Kafka Event Streaming": 70, "Java": 65, "Agile & Scrum": 60},
                "account_id": new_acc_id,
            },
        )

        # Evaluate ONLY Java under the new JD
        java_kata = client.post(
            "/api/prep/elai",
            headers=headers,
            json={"associate_id": assoc_id, "account_id": new_acc_id, "target_skill": "Java"},
        ).json()["coding_kata"]
        client.post(
            "/api/interview/evaluate",
            headers=headers,
            json={
                "associate_id": assoc_id,
                "account_id": new_acc_id,
                "skill_topic": "Java",
                "question": java_kata["interview_question"],
                "candidate_answer": java_kata["sample_strong_answer"],
                "code": java_kata["sample_strong_code"],
                "language": java_kata["language"],
                "test_cases": java_kata["test_cases"],
            },
        )

        dash = client.get(f"/api/readiness/{assoc_id}", headers=headers).json()
        heatmap_skills = {s["skill"] for s in dash["skill_heatmap"]}
        eval_skills = {e["skill_topic"] for e in dash["recent_evaluations"]}
        assert heatmap_skills == {"Java", "Agile & Scrum"}
        assert eval_skills == {"Java"}
        assert "Kafka Event Streaming" not in heatmap_skills
        assert "Kafka Event Streaming" not in eval_skills

        pdf_bytes = client.get(f"/api/readiness/{assoc_id}/report.pdf", headers=headers).content
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pdf_text = "\n".join(page.extract_text() or "" for page in reader.pages)
        assert "Java" in pdf_text
        assert "Agile & Scrum" in pdf_text
        assert "Kafka Event Streaming" not in pdf_text
