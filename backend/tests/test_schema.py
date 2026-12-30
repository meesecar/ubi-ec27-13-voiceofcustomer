"""Isolated _test PostgreSQL tests for Alembic migration, constraints, triggers, and indexes."""

import os
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest
from alembic.config import Config
from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.exc import DBAPIError, IntegrityError

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parent.parent
EXPECTED_TABLES = {
    "complaints",
    "themes",
    "complaint_themes",
    "response_plans",
    "users",
    "audit_log",
    "quality_checks",
    "agent_runs",
    "doc_chunks",
}


def require_test_database_url(raw_url: str | None) -> str:
    """Validate explicit TEST_DATABASE_URL; refuse any non-'_test' database."""
    if not raw_url:
        raise RuntimeError(
            "TEST_DATABASE_URL must be set explicitly (no fallback to DATABASE_URL)."
        )
    db_name = urlparse(raw_url).path.lstrip("/")
    if not db_name.endswith("_test"):
        raise RuntimeError(
            f"Refusing destructive tests against database '{db_name}': name must end with '_test'."
        )
    return raw_url


def make_alembic_config(db_url: str) -> Config:
    """Build an Alembic Config bound strictly to the validated test database URL."""
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _get_optional_test_url() -> str:
    raw = os.environ.get("TEST_DATABASE_URL")
    if not raw:
        pytest.skip("TEST_DATABASE_URL not set; skipping live Postgres schema tests.")
    return require_test_database_url(raw)


def test_guard_rejects_missing_or_non_test_database_url() -> None:
    """Destructive test guard must never allow main databases like 'voc'."""
    with pytest.raises(RuntimeError, match="no fallback"):
        require_test_database_url(None)
    with pytest.raises(RuntimeError, match="must end with '_test'"):
        require_test_database_url("postgresql+psycopg://voc:pw@127.0.0.1:5432/voc")
    ok_url = "postgresql+psycopg://voc:pw@127.0.0.1:5433/voc_test"
    assert require_test_database_url(ok_url) == ok_url


@pytest.fixture(scope="module")
def test_db() -> tuple[str, Engine]:
    """Reset voc_test, run upgrade -> upgrade -> downgrade -> upgrade, and yield engine."""
    url = _get_optional_test_url()
    cfg = make_alembic_config(url)
    engine = create_engine(url, pool_pre_ping=True)

    command.upgrade(cfg, "head")
    command.upgrade(cfg, "head")  # idempotent no-op
    command.downgrade(cfg, "base")
    # Ensure downgrade leaves zero application tables behind.
    assert EXPECTED_TABLES.isdisjoint(set(inspect(engine).get_table_names()))
    command.upgrade(cfg, "head")

    yield url, engine
    engine.dispose()


@pytest.fixture()
def conn(test_db: tuple[str, Engine]):
    """Provide a connection wrapped in a rolled-back transaction per test."""
    _, engine = test_db
    with engine.connect() as connection:
        txn = connection.begin()
        try:
            yield connection
        finally:
            txn.rollback()


def _insert_complaint(conn, complaint_id: str, state: str | None = "CA", embedding=None) -> None:
    conn.execute(
        text(
            "INSERT INTO complaints (complaint_id, date_received, product, issue, state, embedding)"
            " VALUES (:cid, :dt, :prod, :iss, :st, :emb)"
        ),
        {
            "cid": complaint_id,
            "dt": date(2026, 1, 15),
            "prod": "Credit card",
            "iss": "Unexpected fee",
            "st": state,
            "emb": embedding,
        },
    )


def _insert_user(conn, email: str, role: str = "handler") -> int:
    return conn.execute(
        text(
            "INSERT INTO users (email, full_name, password_hash, role)"
            " VALUES (:email, 'Demo User',"
            " '$2b$12$dummyhashvalue000000000000000000000000000000000000000', :role)"
            " RETURNING id"
        ),
        {"email": email, "role": role},
    ).scalar_one()


def _vec(val: float = 0.01) -> str:
    return "[" + ",".join([f"{val:.4f}"] * 768) + "]"


def test_migration_creates_all_nine_tables_and_matches_models(test_db: tuple[str, Engine]) -> None:
    """All 9 tables exist after upgrade head, and alembic check reports zero drift."""
    url, engine = test_db
    assert EXPECTED_TABLES.issubset(set(inspect(engine).get_table_names()))
    command.check(make_alembic_config(url))


def test_complaints_unique_id_long_state_and_nullable_embedding(conn) -> None:
    """complaints accepts full territory state & NULL embedding, rejects duplicate ID."""
    _insert_complaint(conn, "C-1001", state="UNITED STATES MINOR OUTLYING ISLANDS", embedding=None)
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _insert_complaint(conn, "C-1001")


def test_themes_and_complaint_themes_constraints(conn) -> None:
    """themes.name unique; complaint_themes enforces unique pair, method, and confidence [0,1]."""
    _insert_complaint(conn, "C-2001")
    tid = conn.execute(
        text("INSERT INTO themes (name) VALUES ('unexpected fee') RETURNING id")
    ).scalar_one()

    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(text("INSERT INTO themes (name) VALUES ('unexpected fee')"))

    conn.execute(
        text(
            "INSERT INTO complaint_themes (complaint_id, theme_id, method, confidence)"
            " VALUES ('C-2001', :tid, 'keyword', 0.85)"
        ),
        {"tid": tid},
    )
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO complaint_themes (complaint_id, theme_id, method, confidence)"
                    " VALUES ('C-2001', :tid, 'keyword', 0.5)"
                ),
                {"tid": tid},
            )
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _insert_complaint(conn, "C-2002")
            conn.execute(
                text(
                    "INSERT INTO complaint_themes (complaint_id, theme_id, method, confidence)"
                    " VALUES ('C-2002', :tid, 'guess', 0.5)"
                ),
                {"tid": tid},
            )
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _insert_complaint(conn, "C-2003")
            conn.execute(
                text(
                    "INSERT INTO complaint_themes (complaint_id, theme_id, method, confidence)"
                    " VALUES ('C-2003', :tid, 'llm', 1.2)"
                ),
                {"tid": tid},
            )


def test_users_role_allowlist_and_case_insensitive_email(conn) -> None:
    """users allows only handler/approver and enforces lower(email) uniqueness."""
    _insert_user(conn, "alice@example.local", "handler")
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _insert_user(conn, "ALICE@EXAMPLE.LOCAL", "handler")
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            _insert_user(conn, "bob@example.local", "superadmin")


def test_response_plans_default_consistency_freeze_and_restrict(conn) -> None:
    """response_plans defaults to draft, requires reviewer+timestamp, freezes decided rows."""
    _insert_complaint(conn, "C-3001")
    approver_id = _insert_user(conn, "lead@example.local", "approver")

    row = conn.execute(
        text(
            "INSERT INTO response_plans (complaint_id, plan_summary, draft_reply)"
            " VALUES ('C-3001', 'Refund fee', 'We are sorry.') RETURNING id, status"
        )
    ).one()
    plan_id, status = row
    assert status == "draft"

    # Invalid status
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO response_plans (complaint_id, plan_summary, draft_reply, status)"
                    " VALUES ('C-3001', 'S', 'R', 'sent')"
                )
            )
    # ready_to_send missing reviewed_by
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO response_plans (complaint_id, plan_summary, draft_reply,"
                    " status, decided_at) VALUES ('C-3001', 'S', 'R', 'ready_to_send', :now)"
                ),
                {"now": datetime.now(UTC)},
            )
    # ready_to_send missing decided_at
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO response_plans (complaint_id, plan_summary, draft_reply,"
                    " status, reviewed_by) VALUES ('C-3001', 'S', 'R', 'ready_to_send', :uid)"
                ),
                {"uid": approver_id},
            )
    # Complaint deletion blocked while plan exists
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(text("DELETE FROM complaints WHERE complaint_id = 'C-3001'"))

    # Approve the draft cleanly
    conn.execute(
        text(
            "UPDATE response_plans SET status = 'ready_to_send', reviewed_by = :uid,"
            " decided_at = :now WHERE id = :pid"
        ),
        {"uid": approver_id, "now": datetime.now(UTC), "pid": plan_id},
    )
    # Decided row is frozen against UPDATE and DELETE
    with pytest.raises(DBAPIError, match="immutable"):
        with conn.begin_nested():
            conn.execute(
                text("UPDATE response_plans SET draft_reply = 'Tampered!' WHERE id = :pid"),
                {"pid": plan_id},
            )
    with pytest.raises(DBAPIError, match="immutable"):
        with conn.begin_nested():
            conn.execute(
                text("DELETE FROM response_plans WHERE id = :pid"),
                {"pid": plan_id},
            )
    # Reviewer deletion blocked by ON DELETE RESTRICT
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": approver_id})


def test_audit_log_blocks_update_delete_truncate_and_actor_delete(conn) -> None:
    """audit_log is strictly append-only including TRUNCATE; actor FK uses RESTRICT."""
    user_id = _insert_user(conn, "auditor@example.local", "approver")
    audit_id = conn.execute(
        text(
            "INSERT INTO audit_log (actor_id, action, entity_type, entity_id)"
            " VALUES (:uid, 'plan_approved', 'response_plan', '1') RETURNING id"
        ),
        {"uid": user_id},
    ).scalar_one()

    with pytest.raises(DBAPIError, match="append-only"):
        with conn.begin_nested():
            conn.execute(
                text("UPDATE audit_log SET action = 'tampered' WHERE id = :aid"),
                {"aid": audit_id},
            )
    with pytest.raises(DBAPIError, match="append-only"):
        with conn.begin_nested():
            conn.execute(text("DELETE FROM audit_log WHERE id = :aid"), {"aid": audit_id})
    with pytest.raises(DBAPIError, match="append-only"):
        with conn.begin_nested():
            conn.execute(text("TRUNCATE audit_log"))
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(text("DELETE FROM users WHERE id = :uid"), {"uid": user_id})


def test_agent_runs_step_bounds_and_doc_chunks_vector_constraints(conn) -> None:
    """agent_runs caps step_count [0,8]; doc_chunks requires embedding & unique position."""
    _insert_complaint(conn, "C-4001")
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO agent_runs (complaint_id, status, step_count)"
                    " VALUES ('C-4001', 'step_limit', 9)"
                )
            )
    # Orphan FK
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO agent_runs (complaint_id, status, step_count)"
                    " VALUES ('NO-SUCH-ID', 'failed', 1)"
                )
            )
    # doc_chunks requires non-null embedding
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO doc_chunks (doc_source, chunk_index, content, embedding)"
                    " VALUES ('guide.md', 0, 'text', NULL)"
                )
            )
    conn.execute(
        text(
            "INSERT INTO doc_chunks (doc_source, chunk_index, content, embedding)"
            " VALUES ('guide.md', 0, 'Fee waiver rules', :emb)"
        ),
        {"emb": _vec(0.1)},
    )
    with pytest.raises(IntegrityError):
        with conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO doc_chunks (doc_source, chunk_index, content, embedding)"
                    " VALUES ('guide.md', 0, 'Duplicate', :emb)"
                ),
                {"emb": _vec(0.2)},
            )


def test_indexes_and_cosine_similarity_query(conn) -> None:
    """All planned B-tree, composite, unique, and plain HNSW indexes exist and query cleanly."""
    rows = conn.execute(
        text("SELECT indexname, indexdef FROM pg_indexes WHERE schemaname = 'public'")
    ).all()
    index_defs = {name: definition for name, definition in rows}

    required = {
        "ix_complaints_product_date",
        "ix_complaints_issue",
        "ix_complaints_state",
        "ix_complaints_date_received",
        "ix_complaints_embedding_hnsw",
        "ix_complaint_themes_theme_id",
        "uq_users_email_lower",
        "ix_agent_runs_complaint_id_started_at",
        "ix_response_plans_status_created_at",
        "ix_response_plans_complaint_id",
        "ix_audit_log_created_at",
        "ix_audit_log_entity",
        "ix_quality_checks_run_id",
        "ix_quality_checks_executed_at",
        "ix_doc_chunks_doc_source",
        "ix_doc_chunks_embedding_hnsw",
    }
    assert required.issubset(set(index_defs.keys()))
    assert "USING hnsw" in index_defs["ix_doc_chunks_embedding_hnsw"]
    assert "USING hnsw" in index_defs["ix_complaints_embedding_hnsw"]
    assert "WHERE" not in index_defs["ix_complaints_embedding_hnsw"].upper()

    conn.execute(
        text(
            "INSERT INTO doc_chunks (doc_source, chunk_index, content, embedding)"
            " VALUES ('g.md', 0, 'Close match', :e1), ('g.md', 1, 'Far match', :e2)"
        ),
        {"e1": _vec(0.5), "e2": _vec(-0.5)},
    )
    top = conn.execute(
        text("SELECT content FROM doc_chunks ORDER BY embedding <=> CAST(:q AS vector) LIMIT 1"),
        {"q": _vec(0.5)},
    ).scalar_one()
    assert top == "Close match"
