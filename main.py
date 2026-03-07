from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from apscheduler.schedulers.background import BackgroundScheduler
from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.automation import AutomationService, LeadScorer
from app.config import settings
from app.db import Base, SessionLocal, engine, get_db
from app.models import Lead
from app.schemas import LeadCreate, LeadRead, LeadWithTasks, ProcessResult, TaskRead

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger(__name__)

scheduler = BackgroundScheduler(timezone="UTC")
automation_service = AutomationService()



def process_due_tasks_job() -> None:
    db = SessionLocal()
    try:
        result = automation_service.process_due_tasks(db)
        if result["processed"]:
            logger.info("Processed due tasks: %s", result)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    scheduler.add_job(
        process_due_tasks_job,
        trigger="interval",
        seconds=settings.scheduler_poll_seconds,
        id="process_due_tasks",
        replace_existing=True,
    )
    scheduler.start()
    logger.info("Scheduler started. Polling every %s seconds.", settings.scheduler_poll_seconds)
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)
        logger.info("Scheduler stopped.")


app = FastAPI(title=settings.app_name, version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "app": settings.app_name}


@app.post("/leads", response_model=LeadWithTasks, status_code=201)
def create_lead(payload: LeadCreate, db: Session = Depends(get_db)) -> LeadWithTasks:
    lead = Lead(**payload.model_dump())
    db.add(lead)
    db.commit()
    db.refresh(lead)

    qualification = LeadScorer.score(lead)
    lead.score = qualification.score
    lead.status = qualification.status
    lead.temperature = qualification.temperature
    lead.qualification_reason = qualification.reason
    db.commit()
    db.refresh(lead)

    tasks = automation_service.create_lead_tasks(db, lead)
    return LeadWithTasks(lead=LeadRead.model_validate(lead), tasks=[TaskRead.model_validate(t) for t in tasks])


@app.get("/leads/{lead_id}", response_model=LeadWithTasks)
def get_lead(lead_id: int, db: Session = Depends(get_db)) -> LeadWithTasks:
    lead = db.scalar(select(Lead).options(selectinload(Lead.tasks)).where(Lead.id == lead_id))
    if not lead:
        raise HTTPException(status_code=404, detail="Lead not found")
    return LeadWithTasks(lead=LeadRead.model_validate(lead), tasks=[TaskRead.model_validate(t) for t in lead.tasks])


@app.get("/leads", response_model=list[LeadRead])
def list_leads(db: Session = Depends(get_db)) -> list[LeadRead]:
    leads = db.scalars(select(Lead).order_by(Lead.created_at.desc())).all()
    return [LeadRead.model_validate(lead) for lead in leads]


@app.post("/automation/process-due", response_model=ProcessResult)
def process_due(db: Session = Depends(get_db)) -> ProcessResult:
    result = automation_service.process_due_tasks(db)
    return ProcessResult(**result)
