# DeploySense AI

**Autonomous Account-Readiness, Skill-Adaptive Interview & Manager Verification Platform**

DeploySense AI bridges the gap between candidate resumes, internal upskilling, and client project deployment. Associates follow an end-to-end, AI-guided readiness pipeline tailored to a real target Job Description (JD), while Managers govern their direct team, verify updated skills, and authorize client deployment based on an empirical **85% Account Clearance Probability Score (ACPS)**.

---

## 1. Problem

Enterprise delivery teams, internal mobility programs, and technical hiring pipelines face five recurring bottlenecks:

- **Unverified & Mismatched Skill Claims**: Resumes and self-ratings rarely reflect production readiness against an exact client JD; unrelated or incomplete uploads waste reviewer time.
- **Generic One-Size-Fits-All Preparation**: Skilled engineers (75%+) waste hours on beginner tutorials, while beginners (0%) are overwhelmed without foundational guidance or structured daily timelines.
- **One-Language Assessment Mismatch**: Platforms force every skill into a single coding template—testing Java, Git & GitHub, SQL, Data Visualization (`matplotlib`/`seaborn`), or non-coding skills (Agile/Leadership) in an irrelevant Python editor.
- **Subjective & Unproctored Evaluations**: Ad-hoc mock interviews suffer from inconsistent grading, lack edge-case validation, and offer weak protection against tab switching, multi-person assistance, phones, or earbuds.
- **Missing Governance & Cluttered Reporting**: Associates lack a clear Manager sign-off chain, and readiness reports mix old unrelated skills instead of reporting strictly on the target JD.

---

## 2. Our Solution

DeploySense AI replaces guesswork with an auditable, role-governed, 5-step readiness engine:

- **Strict Document & JD Verification**: Parses uploaded PDF/DOCX/TXT Job Descriptions and Resumes (or typed skills), rejects unrelated documents (e.g., academic marksheets, invoices) upfront, and computes weighted skill gaps dynamically with zero pre-seeded mock profiles.
- **Mandatory 1-Manager-per-Associate Hierarchy**: Every Associate belongs to one reporting Manager (chosen at Sign Up or created/reassigned in the Manager Team Dashboard). Managers inspect team readiness dashboards, download latest reports, and mark updated skills as **Verified**.
- **User-Defined Day-Wise Plan & Real-Time Slot Locking**: Generates a personalized daily study schedule aligned to the exact days before the interview and locks proctored internal interview slots against real local time (`opens 10 mins prior`).
- **Level-Adaptive AI Tutor (ELAI)**: Dynamically scales lessons (`Introduction` → `Beginner` → `Intermediate` → `Advanced`), produces 8–10 structured tutor concepts, `6+` interactive mastery flashcards, and skill-matched assessments via Google Gemini / OpenAI (with deterministic local fallback).
- **Skill-Adaptive Assessment Environments & MAD-HAC Debate**:
  - Automatically adapts the test workspace per skill: **Python 3** (including **Data Visualization** with `matplotlib.pyplot` & `seaborn`), **Java 22**, **JavaScript**, **Git & GitHub CLI**, **SQL (SQLite)**, **Non-Coding Scenario Evaluation** (no code editor), or **Authenticated 5–10 Question MCQs**.
  - Runs a bounded **Multi-Agent Debate & Hierarchical Actor-Critic (MAD-HAC)** loop (Interviewer vs. Strict Reviewer over up to 2 rounds + Meta-Supervisor `>= 85%` pass gate) paired with live **Camera & Browser Proctoring**.
- **JD-Only Readiness Report & Executive PDF**: Calculates empirical **Bayesian Knowledge Tracing (BKT)** mastery (`0%` until assessed) and exports a branded PDF Readiness Dossier displaying **strictly the active JD skills**.

---

## 3. Process Workflow

```text
┌──────────────────────────────────────────────────────────────────────────────┐
│                     ROLE-BASED AUTHENTICATION & TEAM SETUP                   │
│  • Manager signs up -> accesses Team Dashboard (Add / Assign Associates)     │
│  • Associate signs up (selects 1 mandatory Manager) -> enters 5-Step Track   │
└───────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ STEP 1: Match JD & Resume                                                    │
│  • Upload PDF/DOCX/TXT JD & Resume or type skills                            │
│  • Rejects unrelated docs; computes weighted skill gaps against active JD    │
└───────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ STEP 2: Day-Wise Study Plan & Interview Slots                                │
│  • Enter days remaining -> generates real-calendar daily modules             │
│  • Book real date/time panel slots (time-gated launch countdown)             │
└───────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ STEP 3: Level-Adaptive Study Guide (ELAI)                                    │
│  • Selects tier from skill % (0% Intro, <50% Beginner, <75% Inter., 75%+ Adv)│
│  • Generates 8–10 lessons, pitfalls, 6+ flashcards & skill-matched kata      │
└───────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ STEP 4: Proctored Assessment (Skill-Adaptive + MAD-HAC + Vision)             │
│  • Python / DataViz (matplotlib, seaborn) / Java / JS / Git CLI / SQL /      │
│    Non-Coding Scenario (no code test) / Authenticated 5–10 MCQs              │
│  • Proctoring: 1 person check, phone & AirPods detection, tab/paste logs     │
│  • Score >= 85% -> PASS to BKT | Score < 85% -> Remediate back to Step 3     │
└───────────────────────────────────────┬──────────────────────────────────────┘
                                        │
                                        ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ STEP 5: Readiness Report, PDF Export & Manager Sign-Off                      │
│  • BKT computes empirical ACPS strictly across active JD skills              │
│  • Download JD-filtered PDF Report                                           │
│  • Manager views employee report, verifies updated skills & approves deploy  │
└──────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Tech Stacks

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, Vite 5, Tailwind CSS 3, Lucide React |
| **Backend API** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, Pydantic Settings, HTTPX |
| **AI & Vision** | Google Gemini API (Text + Vision) / OpenAI API with Deterministic Local Fallback |
| **Code & CLI Runtimes** | Python `ast` + isolated Subprocess (`matplotlib.pyplot` / `seaborn` aware), Java 22 (`javac` / `java`), Node.js, Git CLI, SQLite3 |
| **Document & Image Processing** | `pypdf`, `python-docx`, `fpdf2`, `Pillow` |
| **Storage & Security** | SQLite (`deploysense.db`), JSON Snapshot Store (`store_snapshot.json`), PBKDF2-HMAC-SHA256, HMAC-SHA256 JWT |
| **Testing** | Pytest (`pytest`, `pytest-asyncio`) with isolated temp fixtures (`conftest.py`) |

---

## 5. How to Run?

### Prerequisites
- **Python 3.11+**
- **Node.js 18+ & npm**
- **Optional (for full Java / Git sandbox tracks)**: JDK (`javac` & `java`) and Git installed on PATH

### Step 1: Configure Environment Variables
Copy `.env.example` to `.env` in the project root (`c:\Users\user\Desktop\DeploySenseAI\.env`):

```powershell
Copy-Item .env.example .env
```

Add your API key inside `.env` (leave blank to run offline in local fallback mode):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.5-flash
READINESS_THRESHOLD=85.0
```

### Step 2: Start the Backend Server (FastAPI)

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

- Backend API & Swagger Docs: `http://127.0.0.1:8000/docs`

### Step 3: Start the Frontend App (React + Vite)
Open a second PowerShell terminal:

```powershell
cd frontend
npm install
npm run dev
```

- Application UI: `http://localhost:5173`

### Step 4: First-Time Usage Flow
1. On the Sign Up screen, register a **Manager** account first.
2. Either add/assign Associates inside the Manager's **Team Dashboard**, or sign up as an **Associate** and select your **Assigned Manager**.
3. Follow Steps **1 → 5** on the Associate track (`Match JD & Resume` → `Study Plan & Slots` → `Study Guide` → `Proctored Interview` → `Readiness Report`), then verify updated skills and download the JD-scoped PDF report from the **Manager** or **Associate** view.

### Step 5: Run Tests & Production Build

```powershell
# Backend test suite (21 automated tests, isolated from live DB)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend production bundle check
cd ..\frontend
npm run build
```

---

## 6. Output Screenshots

### Screenshot 1 (`sc1`): JD, Resume Gap Matching & Day-Wise Study Plan
![sc1](sc1.png)

### Screenshot 2 (`sc2`): Adaptive Study Guide & Skill-Adaptive Proctored Interview
![sc2](sc2.png)

### Screenshot 3 (`sc3`): Manager Team Dashboard, Skill Verification & JD Readiness Report
![sc3](sc3.png)
