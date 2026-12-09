from app.schemas import AssociateDeltaProfile, AssociateProfileRequest
from app.services.auth_service import UserPublic
from app.services.twin_service import profile_associate_delta
from app.store import store


def seed_demo_data() -> None:
    """No pre-seeded accounts or skills. Data is created strictly from user input."""
    return None


def ensure_user_profile(user: UserPublic, account_id: str | None = None) -> AssociateDeltaProfile:
    """Ensure every authenticated user has an empty-until-provided personal profile."""
    user_accounts = [a.account_id for a in store.accounts.values() if a.owner_user_id == user.user_id]
    target_account_id = account_id if account_id is not None else (user_accounts[0] if user_accounts else "")
    profile_id = user.linked_associate_id or f"prof-{user.user_id}"

    existing = store.get_associate(profile_id)
    if existing:
        if target_account_id and existing.account_id != target_account_id and store.get_account(target_account_id):
            return profile_associate_delta(
                AssociateProfileRequest(
                    associate_id=existing.associate_id,
                    name=existing.name,
                    role=existing.role,
                    experience_years=existing.experience_years,
                    account_id=target_account_id,
                    current_skills=existing.current_skills,
                    resume_summary=existing.resume_summary,
                    git_commit_summary=existing.git_commit_summary,
                )
            )
        return existing

    return profile_associate_delta(
        AssociateProfileRequest(
            associate_id=profile_id,
            name=user.name,
            role="Manager" if user.role in {"manager", "delivery_manager"} else "Software Engineer",
            experience_years=0.0,
            account_id=target_account_id,
            current_skills={},
            resume_summary="",
            git_commit_summary=[],
        )
    )
