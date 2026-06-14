from datetime import datetime

from pydantic import BaseModel, Field


class ProcessingJobCreate(BaseModel):
    stage: str = Field(default="queued", max_length=128)
    message: str | None = None


class ProcessingJobUpdate(BaseModel):
    status: str = Field(max_length=32, examples=["running"])
    progress: int = Field(ge=0, le=100, examples=[50])
    stage: str = Field(max_length=128, examples=["entity_extraction"])
    message: str | None = Field(default=None, examples=["Extracting materials and properties"])
    error: str | None = None


class ProcessingJobRead(BaseModel):
    id: str
    owner_id: str
    status: str
    progress: int
    stage: str
    message: str | None
    error: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
