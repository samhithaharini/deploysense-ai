import pytest

import app.db as db_mod
from app.store import store


@pytest.fixture(scope="session", autouse=True)
def isolated_test_storage(tmp_path_factory):
    """Redirect SQLite DB and JSON store snapshots to an isolated temp directory during pytest."""
    test_dir = tmp_path_factory.mktemp("deploysense_test_data")
    orig_db_path = db_mod.DB_PATH
    orig_snapshot_path = store.snapshot_path

    db_mod.DB_PATH = test_dir / "test_deploysense.db"
    db_mod.init_db()

    store.snapshot_path = test_dir / "test_store_snapshot.json"
    store.accounts.clear()
    store.associates.clear()
    store.capsules.clear()
    store.evaluations.clear()
    store.bkt_skill_state.clear()
    store.bkt_history.clear()
    store.deployment_approvals.clear()

    yield

    db_mod.DB_PATH = orig_db_path
    store.snapshot_path = orig_snapshot_path
