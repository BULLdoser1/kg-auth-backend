from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.jobs import ProcessingJobCreate, ProcessingJobRead, ProcessingJobUpdate
from app.services.jobs import (
    create_processing_job,
    get_processing_job,
    list_processing_jobs,
    update_processing_job,
)

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.post("", response_model=ProcessingJobRead, status_code=status.HTTP_201_CREATED)
async def create_job(
    payload: ProcessingJobCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> object:
    return await create_processing_job(db, current_user, payload)


@router.get("", response_model=list[ProcessingJobRead])
async def list_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[object]:
    return await list_processing_jobs(db, current_user)


@router.get("/{job_id}", response_model=ProcessingJobRead)
async def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> object:
    job = await get_processing_job(db, current_user, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.patch("/{job_id}", response_model=ProcessingJobRead)
async def update_job(
    job_id: str,
    payload: ProcessingJobUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> object:
    job = await get_processing_job(db, current_user, job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return await update_processing_job(db, job, payload)
