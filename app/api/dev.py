from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.schemas.jobs import JobStatus
from app.services.event_bus import publish_event

router = APIRouter(prefix="/dev", tags=["dev"])


class JobEventPayload(BaseModel):
    status: JobStatus = Field(default=JobStatus.running, examples=[JobStatus.running])
    progress: int = Field(default=50, ge=0, le=100, examples=[50])
    stage: str = Field(default="entity_extraction", examples=["entity_extraction"])
    message: str | None = Field(default=None, examples=["Extracting materials and properties"])
    extra: dict[str, Any] = Field(default_factory=dict)


class PublishEventResponse(BaseModel):
    channel: str
    subscribers: int
    payload: dict[str, Any]


@router.post("/jobs/{job_id}/events", response_model=PublishEventResponse)
async def publish_job_event(job_id: str, payload: JobEventPayload) -> PublishEventResponse:
    event_payload = {
        "type": "update",
        "job_id": job_id,
        "status": payload.status.value,
        "progress": payload.progress,
        "stage": payload.stage,
        "message": payload.message,
        **payload.extra,
    }
    channel = f"job:{job_id}"
    subscribers = await publish_event(channel, event_payload)
    return PublishEventResponse(channel=channel, subscribers=subscribers, payload=event_payload)
