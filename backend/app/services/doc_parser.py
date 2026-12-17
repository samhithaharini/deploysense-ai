import io
import re
from pathlib import Path
from typing import Optional

from docx import Document
from pypdf import PdfReader

from app.services.llm_client import llm_client


KNOWN_SKILL_PATTERNS: list[tuple[str, list[str]]] = [
    ("Spring Security JWT", ["spring security", "jwt", "oauth2", "oauth", "rbac", "jwks"]),
    ("Spring Boot", ["spring boot", "spring mvc", "spring data", "jpa", "spring"]),
    ("Async Concurrency", ["async", "asyncio", "concurrency", "completablefuture", "multithread", "threadpool", "semaphore"]),
    ("Kafka Event Streaming", ["kafka", "event streaming", "dead-letter", "dlq", "idempoten", "rabbitmq"]),
    ("React", ["react", "reactjs", "next.js", "redux", "tailwind", "vite"]),
    ("Python", ["python", "fastapi", "django", "flask", "pydantic", "pytest", "pandas", "numpy"]),
    ("AWS Cloud & Containers", ["aws", "docker", "kubernetes", "eks", "ecs", "terraform", "cloud"]),
    ("Java", ["java ", "jdk", "maven", "gradle"]),
    ("SQL & Databases", ["postgres", "postgresql", "mysql", "oracle", "sql", "mongodb", "redis", "sqlite"]),
    ("TypeScript", ["typescript"]),
    ("JavaScript", ["javascript", "node.js", "nodejs", "express", "es6"]),
    ("Docker", ["docker", "dockerfile", "container"]),
    ("Kubernetes", ["kubernetes", "k8s", "helm"]),
    ("Generative AI & LLMs", ["llm", "gemini", "openai", "langchain", "langgraph", "rag", "prompt engineering"]),
    ("Data Visualization", ["data visualization", "matplotlib", "seaborn", "pyplot", "plotly", "tableau", "power bi"]),
    ("Git & GitHub", ["git", "github", "gitlab", "ci/cd", "jenkins", "github actions"]),
    ("Agile & Scrum", ["agile", "scrum", "kanban", "sprint planning", "scrum master"]),
    ("Communication & Leadership", ["communication", "stakeholder management", "leadership", "mentoring"]),
    ("System Design", ["system design", "microservices", "load balancer", "caching", "distributed"]),
]

COMPANY_MARKERS = [
    r"\bcompany\s*[:\-]\s*\S+",
    r"\borganization\s*[:\-]\s*\S+",
    r"\bclient\s*[:\-]\s*\S+",
    r"\babout\s+(?:the\s+)?company\b",
    r"\b(?:inc\.?|ltd\.?|llc|pvt\.?\s*ltd\.?|corp\.?|corporation|technologies|solutions|systems|services|labs|bank|fintech|virtusa|infosys|tcs|wipro|accenture|google|microsoft|amazon)\b",
]

ROLE_MARKERS = [
    r"\b(?:role|job\s*title|position|designation)\s*[:\-]\s*\S+",
    r"\b(?:software|backend|frontend|full[\s\-]?stack|cloud|devops|data|ml|ai|qa|test|platform|systems?)\s+(?:engineer|developer|architect|analyst|consultant|lead|manager|specialist)\b",
]

JD_SKILL_SECTION_MARKERS = {
    "required skills", "requirements", "responsibilities", "qualifications", "skills required",
    "must have", "nice to have", "tech stack", "technical skills", "what you will do",
    "what we are looking for", "key skills", "skills", "proficiency",
}

STRONG_MARKSHEET_PHRASES = {
    "statement of marks", "marksheet", "mark sheet", "marks sheet", "grade card",
    "grade sheet", "academic transcript", "provisional certificate", "controller of examinations",
    "marks obtained", "maximum marks", "max marks", "internal marks", "external marks",
    "subject code", "course code", "grade point", "credit points", "hall ticket",
    "register number", "reg. no", "roll no", "roll number",
    "consolidated statement", "end semester", "university examination",
}

SOFT_MARKSHEET_TERMS = {
    "semester", "credits", "grade", "pass", "fail", "theory", "practical", "viva",
    "arrear", "backlog", "total marks", "percentage", "division", "distinction",
    "examination", "exam", "reg no", "s.no", "sl.no",
}

UNRELATED_DOC_SIGNALS = {
    "invoice", "bill to", "subtotal", "tax total", "amount due", "receipt", "payment due",
    "ingredients", "tablespoon", "teaspoon", "preheat oven", "bake for", "calories",
    "boarding pass", "flight number", "itinerary", "medical prescription", "patient name",
    "chapter 1", "once upon a time",
}


def extract_text_from_upload(filename: str, content: bytes) -> str:
    """Extract clean plain text from PDF, DOCX, TXT, or MD uploads."""
    if not content:
        raise ValueError("Uploaded file is empty.")

    ext = Path(filename or "").suffix.lower()
    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(content))
            pages = [page.extract_text() or "" for page in reader.pages]
        except Exception as exc:
            raise ValueError("Invalid or corrupted PDF file.") from exc
        text = "\n".join(pages).strip()
        if not text:
            raise ValueError("Could not extract readable text from the PDF (it may be scanned/image-only).")
        return text

    if ext in {".docx", ".doc"}:
        if ext == ".doc":
            raise ValueError("Legacy .doc binary format is not supported; please save as .docx or .pdf.")
        try:
            doc = Document(io.BytesIO(content))
        except Exception as exc:
            raise ValueError("Invalid or corrupted DOCX file.") from exc
        paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                if row_text:
                    paragraphs.append(row_text)
        text = "\n".join(paragraphs).strip()
        if not text:
            raise ValueError("Could not find readable text inside the DOCX document.")
        return text

    if ext in {".txt", ".md", ""}:
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            text = content.decode("latin-1", errors="ignore")
        text = text.strip()
        if not text:
            raise ValueError("Text file is empty.")
        return text

    raise ValueError(f"Unsupported file format '{ext}'. Only .pdf, .docx, .txt, or .md files are allowed.")


def _count_detected_skills(lower_text: str) -> list[str]:
    found = []
    for canonical, patterns in KNOWN_SKILL_PATTERNS:
        if any(pat in lower_text for pat in patterns):
            found.append(canonical)
    return found


def _looks_like_marksheet(lower_text: str) -> bool:
    strong_hits = sum(1 for phrase in STRONG_MARKSHEET_PHRASES if phrase in lower_text)
    if strong_hits >= 1:
        return True
    # Only treat sgpa/cgpa as marksheet if combined with marks/semester/subject rows (not a resume education line)
    if ("sgpa" in lower_text or "cgpa" in lower_text) and any(
        w in lower_text for w in ("semester", "marks", "subject", "credits", "result")
    ) and not any(w in lower_text for w in ("objective", "experience", "projects", "skills")):
        return True
    soft_hits = sum(1 for term in SOFT_MARKSHEET_TERMS if re.search(rf"\b{re.escape(term)}\b", lower_text))
    score_table_hits = len(re.findall(r"\b\d{1,3}\s*/\s*100\b", lower_text))
    return soft_hits >= 4 or (soft_hits >= 3 and score_table_hits >= 1)


def audit_jd_document(text: str) -> list[str]:
    """
    Account Digital Twin Agent JD verifier:
    Requires:
    1) Not a marksheet, invoice, resume, or unrelated document
    2) Company / Organization name
    3) Role / Job Title
    4) Required skills / responsibilities in sentences or bullet points
    """
    cleaned = text.strip()
    if len(cleaned) < 35 or len(cleaned.split()) < 7:
        raise ValueError("Account Digital Twin Agent: Uploaded JD has too little content to be a real Job Description.")

    lower = f" {cleaned.lower()} "
    if _looks_like_marksheet(lower):
        raise ValueError(
            "Account Digital Twin Agent rejected file: This looks like an Academic Marksheet / Grade Card, not a Job Description."
        )
    if any(bad in lower for bad in UNRELATED_DOC_SIGNALS):
        raise ValueError(
            "Account Digital Twin Agent rejected file: Unrelated document detected, not a Job Description."
        )

    # Check if it's actually a personal Resume uploaded in JD slot
    has_obj = any(k in lower for k in ("career objective", "objective:", "professional summary"))
    has_edu = any(k in lower for k in ("education:", "education\n", "b.tech", "bachelor of", "university"))
    if has_obj and has_edu:
        raise ValueError(
            "Account Digital Twin Agent rejected file: This document looks like a personal Resume rather than a Job Description."
        )

    missing: list[str] = []
    notes: list[str] = []

    has_company = any(re.search(pat, lower) for pat in COMPANY_MARKERS)
    if has_company:
        notes.append("Verified Company/Organization context")
    else:
        missing.append("Company / Organization name (e.g. 'Company: Acme Technologies')")

    has_role = any(re.search(pat, lower) for pat in ROLE_MARKERS)
    if has_role:
        notes.append("Verified Role / Job Title")
    else:
        missing.append("Role / Job Title (e.g. 'Role: Backend Software Engineer')")

    has_skill_section = any(k in lower for k in JD_SKILL_SECTION_MARKERS)
    skill_hits = _count_detected_skills(lower)
    bullet_or_sentence_lines = [
        ln.strip() for ln in cleaned.splitlines()
        if len(ln.strip()) >= 18
    ]
    if (has_skill_section or len(skill_hits) >= 1) and len(bullet_or_sentence_lines) >= 1:
        notes.append(f"Verified Required Skills & Requirements ({len(skill_hits)} tech skill(s) detected)")
    else:
        missing.append("Required Skills / Responsibilities written in sentences or bullet points")

    if missing:
        raise ValueError(
            "Account Digital Twin Agent rejected JD — missing required elements: "
            + "; ".join(missing)
            + "."
        )
    return notes


def audit_resume_document(text: str) -> list[str]:
    """
    Account Digital Twin Agent Resume verifier:
    Requires standard Resume structure:
    1) Candidate Name / Header
    2) Objective / Career Summary
    3) Education
    4) Experience / Projects
    5) Skills
    """
    cleaned = text.strip()
    if len(cleaned) < 40 or len(cleaned.split()) < 8:
        raise ValueError("Account Digital Twin Agent: Uploaded file has too little text to be a valid Resume.")

    lower = f" {cleaned.lower()} "
    if _looks_like_marksheet(lower):
        raise ValueError(
            "Account Digital Twin Agent rejected file: This looks like an Academic Marksheet / Grade Card, not a Resume."
        )
    if any(bad in lower for bad in UNRELATED_DOC_SIGNALS):
        raise ValueError(
            "Account Digital Twin Agent rejected file: Unrelated document detected, not a Resume."
        )

    if any(k in lower for k in ("job description", "we are looking for", "responsibilities include", "client requirements")):
        raise ValueError(
            "Account Digital Twin Agent rejected file: This looks like a Job Description rather than a Resume."
        )

    lines = [ln.strip() for ln in cleaned.splitlines() if ln.strip()]
    first_line = lines[0] if lines else ""
    has_name = (
        bool(re.search(r"\b(?:name|candidate)\s*[:\-]\s*[a-zA-Z]{2,}", lower))
        or (1 <= len(first_line.split()) <= 6 and not any(ch.isdigit() for ch in first_line[:20]))
    )
    has_objective = any(
        k in lower for k in ("objective", "career objective", "summary", "professional summary", "about me", "profile")
    )
    has_education = any(
        k in lower for k in ("education", "b.tech", "b.e", "m.tech", "b.sc", "m.sc", "bachelor", "master", "university", "college", "degree")
    )
    has_experience = any(
        k in lower for k in ("experience", "work experience", "employment", "work history", "internship", "intern", "projects", "worked at", "developed", "years")
    )
    skill_hits = _count_detected_skills(lower)
    has_skills = any(
        k in lower for k in ("skills", "technical skills", "core competencies", "technologies", "tech stack")
    ) or len(skill_hits) >= 2

    missing: list[str] = []
    notes: list[str] = []

    if has_name:
        notes.append("Verified Candidate Name")
    else:
        missing.append("Candidate Name")

    if has_objective:
        notes.append("Verified Objective / Summary")
    else:
        missing.append("Objective / Summary")

    if has_education:
        notes.append("Verified Education")
    else:
        missing.append("Education")

    if has_experience:
        notes.append("Verified Experience / Projects")
    else:
        missing.append("Experience / Projects")

    if has_skills:
        notes.append(f"Verified Skills ({len(skill_hits)} skill(s) detected)")
    else:
        missing.append("Skills section")

    if missing:
        raise ValueError(
            "Account Digital Twin Agent rejected Resume — missing expected resume section(s): "
            + ", ".join(missing)
            + "."
        )
    return notes


async def validate_document_with_llm(text: str, expected_kind: str) -> None:
    """Account Digital Twin Agent AI verification when live Gemini/OpenAI key is active."""
    criteria = (
        "must contain Company name, Role name, and Required skills in sentences or bullet points"
        if expected_kind == "job_description"
        else "must look like a real Resume containing Name, Objective/Summary, Education, Experience/Projects, and Skills"
    )
    res = await llm_client.complete_json(
        system_prompt=(
            "You are the Account Digital Twin Agent verifying uploaded documents before ingestion. "
            "Classify the text into: 'job_description', 'resume', 'marksheet', 'invoice', 'other'. "
            "Return JSON: {\"doc_type\": string, \"is_valid\": boolean, \"reason\": string}."
        ),
        user_prompt=(
            f"Expected type: {expected_kind} ({criteria}). "
            f"Reject marksheets, transcripts, invoices, essays, or incomplete docs.\n\nText:\n{text[:2500]}"
        ),
        temperature=0.0,
    )
    if not res:
        return
    is_valid = res.get("is_valid")
    doc_type = str(res.get("doc_type", "")).lower()
    if is_valid is False or (doc_type and doc_type not in {expected_kind, "jd" if expected_kind == "job_description" else expected_kind}):
        reason = str(res.get("reason", f"Account Digital Twin Agent rejected document as '{doc_type}'."))
        raise ValueError(reason)


def parse_jd_document(text: str, typed_skills: Optional[list[str]] = None, from_file: bool = False) -> dict:
    """Extract detected tech stack, requirement lines, and Account Digital Twin verification notes."""
    verification_notes: list[str] = []
    if from_file:
        verification_notes = audit_jd_document(text)

    lower = f" {text.lower()} "
    detected_skills: list[str] = []
    seen = set()

    def add_skill(name: str) -> None:
        cleaned = name.strip()
        if cleaned and cleaned.lower() not in seen:
            seen.add(cleaned.lower())
            detected_skills.append(cleaned)

    for skill in typed_skills or []:
        add_skill(skill)

    for canonical in _count_detected_skills(lower):
        add_skill(canonical)

    lines = [re.sub(r"^[\-\*\•\d\.\)\s]+", "", ln).strip() for ln in text.splitlines()]
    requirements = [ln for ln in lines if len(ln) >= 15][:8]
    if not requirements and text.strip():
        requirements = [s.strip() for s in re.split(r"[.;]\s+", text.strip()) if len(s.strip()) >= 12][:6]

    if not detected_skills and not requirements:
        raise ValueError("No technical skills or requirements could be extracted from the JD.")

    return {
        "tech_stack": detected_skills,
        "jd_requirements": requirements or [text.strip()[:300]],
        "verification_notes": verification_notes,
    }


def parse_resume_document(
    text: str,
    typed_skills: Optional[dict[str, int]] = None,
    from_file: bool = False,
) -> dict:
    """Extract candidate skills, proficiency, experience years, summary, and verification notes."""
    verification_notes: list[str] = []
    if from_file:
        verification_notes = audit_resume_document(text)

    lower = f" {text.lower()} "
    skills: dict[str, int] = dict(typed_skills or {})

    for canonical, patterns in KNOWN_SKILL_PATTERNS:
        if canonical in skills:
            continue
        hits = sum(1 for pat in patterns if pat in lower)
        if hits > 0:
            skills[canonical] = min(88, 55 + hits * 10)

    exp_match = re.search(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\b", lower)
    experience_years = float(exp_match.group(1)) if exp_match else 2.0

    clean_lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    summary = " ".join(clean_lines[:5])[:500]
    return {
        "skills": skills,
        "experience_years": min(30.0, max(0.0, experience_years)),
        "resume_summary": summary,
        "verification_notes": verification_notes,
    }
