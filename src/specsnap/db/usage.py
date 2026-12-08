"""Durable metering from synchronous Vision threads, including late responses."""

from dataclasses import dataclass

from sqlalchemy import Connection, Engine, func, insert, select, update

from specsnap.core.ids import new_id
from specsnap.db.base import utcnow
from specsnap.db.models import UsageEvent, VisionCall


@dataclass(frozen=True)
class VisionUsage:
    engine: Engine
    job_id: str
    worker_attempt: int

    def start(self, operation: str, variant: str, model: str) -> str:
        call_id = new_id("vc")
        with self.engine.begin() as conn:
            conn.execute(
                insert(VisionCall).values(
                    call_id=call_id,
                    job_id=self.job_id,
                    worker_attempt=self.worker_attempt,
                    operation=operation,
                    variant=variant,
                    model=model,
                    started_at=utcnow(),
                    status="pending",
                )
            )
            self._refresh(conn)
        return call_id

    def finish(
        self,
        call_id: str,
        status: str,
        duration_ms: int,
        input_tokens: int | None,
        output_tokens: int | None,
    ) -> None:
        with self.engine.begin() as conn:
            receipt = conn.execute(
                update(VisionCall)
                .where(
                    VisionCall.call_id == call_id,
                    VisionCall.job_id == self.job_id,
                    VisionCall.status == "pending",
                )
                .values(
                    status=status,
                    duration_ms=duration_ms,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                )
            )
            if receipt.rowcount:
                self._refresh(conn)

    def _refresh(self, conn: Connection) -> None:
        count, n_in, n_out, total_in, total_out = conn.execute(
            select(
                func.count(),
                func.count(VisionCall.input_tokens),
                func.count(VisionCall.output_tokens),
                func.sum(VisionCall.input_tokens),
                func.sum(VisionCall.output_tokens),
            ).where(VisionCall.job_id == self.job_id)
        ).one()
        complete = count == n_in == n_out
        conn.execute(
            update(UsageEvent)
            .where(UsageEvent.job_id == self.job_id)
            .values(
                used_llm=True,
                input_tokens=total_in,
                output_tokens=total_out,
                llm_tokens=total_in + total_out if complete else None,
                usage_status="complete" if complete else "partial",
            )
        )
