"""add pgvector HNSW cosine indexes on products and knowledge_chunks

Revision ID: 0003_add_hnsw_vector_indexes
Revises: 0002_add_users_table
Create Date: 2026-12-15 17:05:00

"""
from typing import Sequence, Union

from alembic import op

revision: str = "0003_add_hnsw_vector_indexes"
down_revision: Union[str, None] = "0002_add_users_table"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_knowledge_chunks_embedding_hnsw
        ON knowledge_chunks
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
        """
    )
    op.execute(
        """
        CREATE INDEX IF NOT EXISTS ix_products_embedding_hnsw
        ON products
        USING hnsw (embedding vector_cosine_ops)
        WITH (m = 16, ef_construction = 64)
        """
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_products_embedding_hnsw")
    op.execute("DROP INDEX IF EXISTS ix_knowledge_chunks_embedding_hnsw")
