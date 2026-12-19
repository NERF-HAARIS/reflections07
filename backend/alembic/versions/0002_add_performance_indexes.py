"""add performance indexes and pgvector hnsw

Revision ID: 0002_add_performance_indexes
Revises: 0001_initial_schema
Create Date: 2026-12-19 13:30:00.000000
"""

from typing import Sequence, Union

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_add_performance_indexes"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index("ix_evidence_atoms_occurred_at", "evidence_atoms", ["occurred_at"])
    op.create_index("ix_evidence_atoms_is_private", "evidence_atoms", ["is_private"])
    op.create_index("ix_findings_status", "findings", ["status"])
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_evidence_atoms_embedding_hnsw "
        "ON evidence_atoms USING hnsw (embedding vector_cosine_ops);"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_evidence_atoms_embedding_hnsw;")
    op.drop_index("ix_findings_status", table_name="findings")
    op.drop_index("ix_evidence_atoms_is_private", table_name="evidence_atoms")
    op.drop_index("ix_evidence_atoms_occurred_at", table_name="evidence_atoms")
