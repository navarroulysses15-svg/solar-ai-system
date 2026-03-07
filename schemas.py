from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.models import LeadStatus, LeadTemperature, TaskChannel, TaskStatus


class LeadCreate(BaseModel):
    full_name: str = Field(..., min_length=2)
    phone: str | None = None
    email: EmailStr | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    zip_code: str | None = None
    source: str | None = None
    utility_provider: str | None = None
    average_bill: float | None = Field(default=None, ge=0)
    homeowner: bool = True
    shade_status: Literal["no_shade", "partial_shade", "heavy_shade", "unknown"] | None = "unknown"
    roof_type: Literal["composite", "tile", "metal", "flat", "unknown"] | None = "unknown"
    wants_battery: bool = False
    appointment_preference: str | None = None
    notes: str | None = None


class LeadRead(BaseModel):
    id: int
    full_name: str
    phone: str | None
    email: str | None
    address: str | None
    city: str | None
    state: str | None
    zip_code: str | None
    source: str | None
    utility_provider: str | None
    average_bill: float | None
    homeowner: bool
    shade_status: str | None
    roof_type: str | None
    wants_battery: bool
    appointment_preference: str | None
    notes: str | None
    score: int
    qualification_reason: str | None
    status: LeadStatus
    temperature: LeadTemperature
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskRead(BaseModel):
    id: int
    lead_id: int
    channel: TaskChannel
    task_type: str
    subject: str | None
    body: str
    run_at: datetime
    status: TaskStatus
    result_message: str | None
    created_at: datetime
    processed_at: datetime | None

    model_config = {"from_attributes": True}


class LeadWithTasks(BaseModel):
    lead: LeadRead
    tasks: list[TaskRead]


class ProcessResult(BaseModel):
    processed: int
    sent: int
    failed: int
    skipped: int
