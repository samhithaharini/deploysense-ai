# DeploySense AI — Autonomous Account-Readiness & Client Interview Platform

An end-to-end MVP prototype featuring:
1. **Account Digital Twin Ingestion** (`POST /api/account/ingest`) — Builds a weighted skill rubric & competency graph from client JDs and tech stacks.
2. **Associate Delta Profiler** (`POST /api/associate/profile`) — Computes prioritized skill gaps comparing associate skills & Git commit signals against the Account Digital Twin.
3. **Adaptive ELAI Micro-Prep** (`POST /api/prep/elai`) — Generates 5-minute "Explain-Like-An-Interview" notes, interactive flashcards, and a targeted coding kata for top gaps.
4. **MAD-HAC Debate & AST Interview Engine** (`POST /api/interview/evaluate`) — Bounded Multi-Agent Debate & Hierarchical Actor-Critic loop (Interviewer vs. Skeptic Critic over max 2 rounds + Meta-Supervisor consensus) backed by a real Python/JS sandbox with Python `ast` static complexity & edge-case checks.
5. **Readiness Gatekeeper & Delivery Manager Cockpit** (`GET /api/readiness/{associate_id}`) — Bayesian Knowledge Tracing (BKT) Account Clearance Probability Score (ACPS), skill heatmap, and deployment decision controls.

---

## Quick Start (Local Demo)

### 1. Backend (FastAPI + Python 3.11+)
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Works immediately **without any API key** in deterministic intelligent mock mode.
- To enable live LLM reasoning, copy `.env.example` to `.env` and set `GEMINI_API_KEY` or `OPENAI_API_KEY`.

### 2. Frontend (React + Vite + Tailwind CSS)
```powershell
cd frontend
npm install
npm run dev
```
- UI URL: `http://localhost:5173`

### 3. Run Automated Tests
```powershell
cd backend
.\.venv\Scripts\pytest -v
```

---

## Pre-Loaded Virtusa Demo Data & Login Accounts
On startup, the platform seeds:
- **Demo Accounts** (or register your own account on the Login screen):
  - **Delivery Manager** (full access + client deployment approval): `manager@virtusa.com` / `Demo@123`
  - **Associate** (candidate practice view): `aarav@virtusa.com` / `Demo@123`
- **Account**: *Tier-1 BFSI Microservices Account* (`Spring Boot`, `React`, `Python`, `Kafka Event Streaming`, `Spring Security JWT`, `Async Concurrency`)
- **Associate 1**: *Aarav Sharma* (Bench Full-Stack Engineer — gaps in Spring Security JWT & Async Concurrency)
- **Associate 2**: *Priya Nair* (Senior Backend Associate — high readiness baseline)
