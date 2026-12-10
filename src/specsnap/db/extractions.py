"""Read the same extraction representation for HTTP and webhook delivery."""

from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from specsnap.api.serialize import serialize_job
from specsnap.db.models import ExtractionJob, ExtractionResult, Review, ScreenTemplate, UsageEvent


def extraction_query() -> Select[tuple[ExtractionJob, ExtractionResult, Review, str, UsageEvent]]:
    latest_review = (
        select(Review.id)
        .where(Review.job_id == ExtractionJob.id)
        .order_by(Review.created_at.desc(), Review.id.desc())
        .limit(1)
        .correlate(ExtractionJob)
        .scalar_subquery()
    )
    return (
        select(ExtractionJob, ExtractionResult, Review, ScreenTemplate.status, UsageEvent)
        .select_from(ExtractionJob)
        .outerjoin(ExtractionResult, ExtractionResult.job_id == ExtractionJob.id)
        .outerjoin(Review, Review.id == latest_review)
        .outerjoin(ScreenTemplate, ScreenTemplate.id == ExtractionJob.template_id)
        .outerjoin(UsageEvent, UsageEvent.job_id == ExtractionJob.id)
    )


async def load_extraction(session: AsyncSession, job: ExtractionJob) -> dict[str, Any]:
    row = (await session.execute(extraction_query().where(ExtractionJob.id == job.id))).one()
    return serialize_job(*row)
