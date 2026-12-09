import json
import math
import re
from pathlib import Path
from typing import Optional

from app.schemas import (
    AccountTwin,
    AssociateDeltaProfile,
    BKTPoint,
    ElaiCapsule,
    InterviewEvaluationResponse,
)


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9\+\#\.]+", text.lower())


def cosine_text_similarity(doc_a: str, doc_b: str) -> float:
    """Lightweight TF vector cosine similarity (no heavy native deps required)."""
    tokens_a = tokenize(doc_a)
    tokens_b = tokenize(doc_b)
    if not tokens_a or not tokens_b:
        return 0.0
    freq_a: dict[str, int] = {}
    freq_b: dict[str, int] = {}
    for t in tokens_a:
        freq_a[t] = freq_a.get(t, 0) + 1
    for t in tokens_b:
        freq_b[t] = freq_b.get(t, 0) + 1
    vocab = set(freq_a) | set(freq_b)
    dot = sum(freq_a.get(w, 0) * freq_b.get(w, 0) for w in vocab)
    norm_a = math.sqrt(sum(v * v for v in freq_a.values()))
    norm_b = math.sqrt(sum(v * v for v in freq_b.values()))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return round(dot / (norm_a * norm_b), 4)


LEGACY_SEED_IDS = {"acc-tier1-bfsi", "acc-enterprise-cloud", "assoc-aarav", "assoc-priya"}


class KnowledgeStore:
    """In-memory + JSON-persisted store for Account Twins, Profiles, Capsules, Evaluations, and BKT state."""

    def __init__(self, snapshot_path: Optional[Path] = None) -> None:
        self.snapshot_path = snapshot_path
        self.accounts: dict[str, AccountTwin] = {}
        self.associates: dict[str, AssociateDeltaProfile] = {}
        self.capsules: dict[str, ElaiCapsule] = {}
        self.evaluations: dict[str, list[InterviewEvaluationResponse]] = {}
        self.bkt_skill_state: dict[str, dict[str, float]] = {}
        self.bkt_history: dict[str, list[BKTPoint]] = {}
        self.deployment_approvals: dict[str, bool] = {}
        self._load()

    def save_account(self, account: AccountTwin) -> None:
        self.accounts[account.account_id] = account
        self._persist()

    def get_account(self, account_id: str) -> Optional[AccountTwin]:
        return self.accounts.get(account_id)

    def save_associate(self, profile: AssociateDeltaProfile) -> None:
        self.associates[profile.associate_id] = profile
        skill_map = self.bkt_skill_state.setdefault(profile.associate_id, {})
        account = self.accounts.get(profile.account_id)
        if account:
            for item in account.skill_rubric:
                raw_level = profile.current_skills.get(item.skill, 35)
                prior = round(max(0.15, min(0.92, raw_level / 100.0)), 4)
                # Keep higher verified mastery if user already proved it, otherwise update to new skill level
                if item.skill not in skill_map:
                    skill_map[item.skill] = prior
                else:
                    skill_map[item.skill] = max(skill_map[item.skill], prior)
        # Also track skills the user added that may not yet be in the current JD rubric
        for sk, val in profile.current_skills.items():
            prior = round(max(0.15, min(0.92, val / 100.0)), 4)
            if sk not in skill_map:
                skill_map[sk] = prior
            else:
                skill_map[sk] = max(skill_map[sk], prior)
        self._persist()

    def get_associate(self, associate_id: str) -> Optional[AssociateDeltaProfile]:
        return self.associates.get(associate_id)

    def save_capsule(self, capsule: ElaiCapsule) -> None:
        key = f"{capsule.associate_id}::{capsule.target_skill}"
        self.capsules[key] = capsule
        self._persist()

    def get_capsule(self, associate_id: str, target_skill: str) -> Optional[ElaiCapsule]:
        return self.capsules.get(f"{associate_id}::{target_skill}")

    def add_evaluation(self, evaluation: InterviewEvaluationResponse) -> None:
        self.evaluations.setdefault(evaluation.associate_id, []).append(evaluation)
        self._persist()

    def get_evaluations(self, associate_id: str) -> list[InterviewEvaluationResponse]:
        return self.evaluations.get(associate_id, [])

    def set_deployment_approval(self, associate_id: str, approved: bool) -> None:
        self.deployment_approvals[associate_id] = approved
        self._persist()

    def _load(self) -> None:
        if not self.snapshot_path or not self.snapshot_path.exists():
            return
        try:
            data = json.loads(self.snapshot_path.read_text(encoding="utf-8"))
            # Profiles, BKT state, and evaluations persist per user;
            # JDs/accounts are kept dynamic per active session (not stale across restarts).
            for k, v in data.get("associates", {}).items():
                if k not in LEGACY_SEED_IDS:
                    self.associates[k] = AssociateDeltaProfile(**v)
            self.bkt_skill_state = {
                k: v for k, v in data.get("bkt_skill_state", {}).items() if k not in LEGACY_SEED_IDS
            }
            for k, pts in data.get("bkt_history", {}).items():
                if k not in LEGACY_SEED_IDS:
                    self.bkt_history[k] = [BKTPoint(**p) for p in pts]
            for k, evs in data.get("evaluations", {}).items():
                if k not in LEGACY_SEED_IDS:
                    self.evaluations[k] = [InterviewEvaluationResponse(**e) for e in evs]
            self.deployment_approvals = {
                k: v for k, v in data.get("deployment_approvals", {}).items() if k not in LEGACY_SEED_IDS
            }
        except Exception:
            pass

    def _persist(self) -> None:
        if not self.snapshot_path:
            return
        payload = {
            "associates": {k: v.model_dump() for k, v in self.associates.items()},
            "bkt_skill_state": self.bkt_skill_state,
            "bkt_history": {k: [p.model_dump() for p in pts] for k, pts in self.bkt_history.items()},
            "evaluations": {k: [e.model_dump() for e in evs] for k, evs in self.evaluations.items()},
            "deployment_approvals": self.deployment_approvals,
        }
        self.snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        self.snapshot_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


store = KnowledgeStore(snapshot_path=Path(__file__).resolve().parent.parent / "data" / "store_snapshot.json")
