"""Index screen families of reviewed OCR results, including historical reviews."""

import json

import sqlalchemy as sa
from alembic import op

from specsnap.pipeline.textlines import screen_group_key

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

INDEX = "ix_extraction_results_screen_group_key"


def upgrade() -> None:
    op.add_column("extraction_results", sa.Column("screen_group_key", sa.String(64)))
    conn = op.get_bind()
    last_id = ""
    while True:
        rows = conn.execute(
            sa.text(
                "SELECT job_id, text_lines FROM extraction_results "
                "WHERE job_id > :last_id AND json_extract(final, '$.source') = 'human' "
                "AND json_type(text_lines) = 'array' ORDER BY job_id LIMIT 256"
            ),
            {"last_id": last_id},
        ).all()
        if not rows:
            break
        updates = []
        for job_id, stored in rows:
            key = screen_group_key(line["text"] for line in json.loads(stored))
            if key is not None:
                updates.append({"job_id": job_id, "key": key})
        if updates:
            conn.execute(
                sa.text(
                    "UPDATE extraction_results SET screen_group_key = :key WHERE job_id = :job_id"
                ),
                updates,
            )
        last_id = rows[-1].job_id
    op.create_index(INDEX, "extraction_results", ["screen_group_key"])


def downgrade() -> None:
    op.drop_index(INDEX, table_name="extraction_results")
    with op.batch_alter_table("extraction_results") as batch:
        batch.drop_column("screen_group_key")
