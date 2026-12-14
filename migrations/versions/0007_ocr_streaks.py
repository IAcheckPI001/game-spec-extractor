"""Bind OCR confirmations to the prediction made before review (ADR-036)."""

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "screen_templates",
        sa.Column("learning_epoch", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("screen_templates", sa.Column("ocr_rule_hash", sa.String(64)))
    op.add_column("extraction_results", sa.Column("ocr_prediction", sa.JSON()))
    # Old confirmations have no first-pass evidence. Keep samples, rules, and
    # the original counters separately for inspection and rollback.
    op.execute("""
        UPDATE screen_templates
        SET settings = json_set(json_insert(settings,
            '$.before_0007', json_object(
                'status', status, 'recent_outcomes', json(recent_outcomes),
                'n', json_extract(settings, '$.n'), 'k', json_extract(settings, '$.k'))),
            '$.n', max(10, coalesce(json_extract(settings, '$.n'), 10)),
            '$.k', max(10, coalesce(json_extract(settings, '$.n'), 10)),
            '$.relearn_n', 3, '$.relearn_k', 3),
            status = 'learning', recent_outcomes = '[]'
        WHERE status != 'disabled'
    """)


def downgrade() -> None:
    # Do not restore an unsafe auto status on a rollback after new reviews.
    op.drop_column("extraction_results", "ocr_prediction")
    op.drop_column("screen_templates", "ocr_rule_hash")
    op.drop_column("screen_templates", "learning_epoch")
