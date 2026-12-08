"""Meter Vision calls and distinguish historical unknown usage from zero."""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    duplicate = bind.execute(
        sa.text("SELECT job_id FROM usage_events GROUP BY job_id HAVING count(*) > 1 LIMIT 1")
    ).scalar_one_or_none()
    if duplicate is not None:
        raise ValueError(f"Duplicate usage_events for {duplicate}; reconcile before migration")
    with op.batch_alter_table("usage_events") as batch:
        batch.create_unique_constraint("uq_usage_events_job_id", ["job_id"])
        batch.alter_column("used_llm", existing_type=sa.Boolean(), nullable=True)
        batch.alter_column("llm_tokens", existing_type=sa.Integer(), nullable=True)
        batch.alter_column("duration_ms", existing_type=sa.Integer(), nullable=True)
        batch.add_column(sa.Column("input_tokens", sa.Integer()))
        batch.add_column(sa.Column("output_tokens", sa.Integer()))
        batch.add_column(
            sa.Column(
                "usage_status", sa.String(24), nullable=False, server_default="legacy_unknown"
            )
        )
    op.execute("""
        UPDATE usage_events SET
            used_llm = CASE WHEN used_llm OR llm_tokens > 0 OR EXISTS (
                SELECT 1 FROM extraction_results r WHERE r.job_id = usage_events.job_id
                AND (json_type(r.vision) = 'object' OR EXISTS (
                    SELECT 1 FROM json_each(r.checks) c
                    WHERE json_extract(c.value, '$.check') = 'vision_reads'
                      AND json_extract(c.value, '$.passed') = 1
                ))
            ) THEN 1 END,
            llm_tokens = nullif(llm_tokens, 0)
    """)
    op.create_table(
        "vision_calls",
        sa.Column("call_id", sa.String(64), primary_key=True),
        sa.Column("job_id", sa.String(64), sa.ForeignKey("extraction_jobs.id"), nullable=False),
        sa.Column("worker_attempt", sa.Integer(), nullable=False),
        sa.Column("operation", sa.String(16), nullable=False),
        sa.Column("variant", sa.String(32), nullable=False),
        sa.Column("model", sa.String(128), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=False),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
    )
    op.create_index("ix_vision_calls_job_id", "vision_calls", ["job_id"])


def downgrade() -> None:
    op.drop_table("vision_calls")
    op.execute("""UPDATE usage_events SET used_llm = coalesce(used_llm, 0),
                  llm_tokens = coalesce(llm_tokens, 0), duration_ms = coalesce(duration_ms, 0)""")
    with op.batch_alter_table("usage_events") as batch:
        batch.drop_constraint("uq_usage_events_job_id", type_="unique")
        batch.drop_column("usage_status")
        batch.drop_column("output_tokens")
        batch.drop_column("input_tokens")
        batch.alter_column("duration_ms", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("llm_tokens", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("used_llm", existing_type=sa.Boolean(), nullable=False)
