from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.processing_job import ProcessingJob
from app.models.user import User
from app.schemas.jobs import JobStatus, ProcessingJobCreate, ProcessingJobUpdate
from app.services.event_bus import publish_event


def job_event_payload(job: ProcessingJob) -> dict[str, object]:
    return {
        "job_id": job.id,
        "status": job.status,
        "progress": job.progress,
        "stage": job.stage,
        "message": job.message,
        "error": job.error,
        "updated_at": job.updated_at.isoformat(),
    }


def job_update_event_payload(job: ProcessingJob) -> dict[str, object]:
    return {"type": "update", **job_event_payload(job)}


async def create_processing_job(
    db: AsyncSession,
    owner: User,
    payload: ProcessingJobCreate,
) -> ProcessingJob:
    job = ProcessingJob(
        owner_id=owner.id,
        status=JobStatus.queued,
        stage=payload.stage,
        message=payload.message,
    )
    db.add(job)

    await db.commit()
    await db.refresh(job)
    await publish_event(f"job:{job.id}", job_update_event_payload(job))
    return job


async def list_processing_jobs(db: AsyncSession, owner: User) -> list[ProcessingJob]:
    jobs = await db.scalars(
        select(ProcessingJob)
        .where(ProcessingJob.owner_id == owner.id)
        .order_by(ProcessingJob.created_at.desc())
    )
    return list(jobs)


async def get_processing_job(db: AsyncSession, owner: User, job_id: str) -> ProcessingJob | None:
    return await db.scalar(
        select(ProcessingJob).where(
            ProcessingJob.id == job_id,
            ProcessingJob.owner_id == owner.id,
        )
    )


async def update_processing_job(
    db: AsyncSession,
    job: ProcessingJob,
    payload: ProcessingJobUpdate,
) -> ProcessingJob:
    job.status = payload.status.value
    job.progress = payload.progress
    job.stage = payload.stage
    job.message = payload.message
    job.error = payload.error
    await db.commit()
    await db.refresh(job)
    await publish_event(f"job:{job.id}", job_update_event_payload(job))
    return job
