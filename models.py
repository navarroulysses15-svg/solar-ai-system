from __future__ import annotations

from datetime import datetime
from enum import Enum

from sqlalchemy import Boolean, DateTime, Enum as SQLEnum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class LeadStatus(str, Enum):
    new = "new"
    qualified = "qualified"
    nurture = "nurture"
    disqualified = "disqualified"
    booked = "booked"


class LeadTemperature(str, Enum):
    hot = "hot"
    warm = "warm"
    cold = "cold"
    dead = "dead"


class TaskChannel(str, Enum):
    sms = "sms"
    email = "email"
    internal = "internal"


class TaskStatus(str, Enum):
    pending = "pending"
    sent = "sent"
    failed = "failed"
    skipped = "skipped"


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), index=True)
    phone: Mapped[str | None] = mapped_column(String(40), nullable=True, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(20), nullable=True)
    zip_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    source: Mapped[str | None] = mapped_column(String(100), nullable=True)
    utility_provider: Mapped[str | None] = mapped_column(String(120), nullable=True)
    average_bill: Mapped[float | None] = mapped_column(Float, nullable=True)
    homeowner: Mapped[bool] = mapped_column(Boolean, default=True)
    shade_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    roof_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    wants_battery: Mapped[bool] = mapped_column(Boolean, default=False)
    appointment_preference: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    score: Mapped[int] = mapped_column(Integer, default=0)
    qualification_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[LeadStatus] = mapped_column(SQLEnum(LeadStatus), default=LeadStatus.new)
    temperature: Mapped[LeadTemperature] = mapped_column(SQLEnum(LeadTemperature), default=LeadTemperature.cold)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    tasks: Mapped[list[AutomationTask]] = relationship(back_populates="lead", cascade="all, delete-orphan")


class AutomationTask(Base):
    __tablename__ = "automation_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), index=True)
    channel: Mapped[TaskChannel] = mapped_column(SQLEnum(TaskChannel), default=TaskChannel.internal)
    task_type: Mapped[str] = mapped_column(String(80), index=True)
    subject: Mapped[str | None] = mapped_column(String(255), nullable=True)
    body: Mapped[str] = mapped_column(Text)
    run_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    status: Mapped[TaskStatus] = mapped_column(SQLEnum(TaskStatus), default=TaskStatus.pending, index=True)
    result_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    lead: Mapped[Lead] = relationship(back_populates="tasks")
