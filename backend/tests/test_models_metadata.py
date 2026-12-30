"""Offline unit tests for SQLAlchemy Base naming conventions and all 9 ORM models (T003)."""

from pgvector.sqlalchemy import Vector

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


def test_metadata_contains_all_nine_mandated_tables() -> None:
    """Base.metadata must declare exactly the 9 mandated domain tables."""
    from app.models import Base

    assert set(Base.metadata.tables.keys()) == EXPECTED_TABLES


def test_constraints_have_deterministic_non_doubled_names() -> None:
    """CheckConstraint names must use the ck_<table>_<name> pattern without double prefixes."""
    from app.models import Base

    check_names = set()
    for table in Base.metadata.tables.values():
        for constraint in table.constraints:
            if constraint.__class__.__name__ == "CheckConstraint":
                assert constraint.name is not None
                assert f"ck_{table.name}_ck_" not in constraint.name, constraint.name
                check_names.add(constraint.name)

    expected_checks = {
        "ck_complaint_themes_method",
        "ck_complaint_themes_confidence",
        "ck_users_role",
        "ck_agent_runs_status",
        "ck_agent_runs_step_count",
        "ck_agent_runs_duration_ms",
        "ck_response_plans_status",
        "ck_response_plans_decision_consistency",
        "ck_doc_chunks_chunk_index",
    }
    assert expected_checks.issubset(check_names)


def test_complaints_state_width_and_vector_nullability() -> None:
    """complaints.state fits full territory names; embeddings follow Q2-C nullability."""
    from app.models import Base

    complaints = Base.metadata.tables["complaints"]
    doc_chunks = Base.metadata.tables["doc_chunks"]

    assert complaints.c.state.type.length == 64
    assert isinstance(complaints.c.embedding.type, Vector)
    assert complaints.c.embedding.type.dim == 768
    assert complaints.c.embedding.nullable is True

    assert isinstance(doc_chunks.c.embedding.type, Vector)
    assert doc_chunks.c.embedding.type.dim == 768
    assert doc_chunks.c.embedding.nullable is False


def test_critical_foreign_keys_use_restrict() -> None:
    """RESTRICT prevents wiping plans or colliding with audit_log append-only trigger."""
    from app.models import Base

    def fk_ondelete(table_name: str, col_name: str) -> str | None:
        col = Base.metadata.tables[table_name].c[col_name]
        fks = list(col.foreign_keys)
        assert len(fks) == 1
        return fks[0].ondelete

    assert fk_ondelete("response_plans", "complaint_id") == "RESTRICT"
    assert fk_ondelete("response_plans", "reviewed_by") == "RESTRICT"
    assert fk_ondelete("audit_log", "actor_id") == "RESTRICT"
    assert fk_ondelete("complaint_themes", "complaint_id") == "CASCADE"
    assert fk_ondelete("response_plans", "agent_run_id") == "SET NULL"


def test_key_unique_and_lookup_indexes_declared() -> None:
    """Primary unique and HNSW/lookup indexes must exist in metadata."""
    from app.models import Base

    all_indexes = {
        idx.name
        for table in Base.metadata.tables.values()
        for idx in table.indexes
        if idx.name is not None
    }

    expected_indexes = {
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
    assert expected_indexes.issubset(all_indexes)
