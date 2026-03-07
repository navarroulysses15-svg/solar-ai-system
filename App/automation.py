from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import AutomationTask, Lead, LeadStatus, LeadTemperature, TaskChannel, TaskStatus
from app.notifications import get_notification_provider


@dataclass
class QualificationResult:
    score: int
    status: LeadStatus
    temperature: LeadTemperature
    reason: str


class LeadScorer:
    @staticmethod
    def score(lead: Lead) -> QualificationResult:
        score = 0
        reasons: list[str] = []

        if lead.homeowner:
            score += 30
            reasons.append("Homeowner")
        else:
            score -= 40
            reasons.append("Not a homeowner")

        if lead.average_bill is not None:
            if lead.average_bill >= 250:
                score += 30
                reasons.append("High utility bill ($250+)")
            elif lead.average_bill >= 150:
                score += 20
                reasons.append("Good utility bill ($150+)")
            elif lead.average_bill >= 90:
                score += 8
                reasons.append("Moderate utility bill ($90+)")
            else:
                score -= 10
                reasons.append("Low utility bill")
        else:
            reasons.append("Average bill unknown")

        utility = (lead.utility_provider or "").strip().lower()
        if utility and utility in settings.serviceable_utility_list:
            score += 15
            reasons.append("Serviceable utility")
        elif utility:
            score -= 5
            reasons.append("Unknown/non-core utility")

        shade = (lead.shade_status or "unknown").lower()
        if shade == "no_shade":
            score += 20
            reasons.append("Low shade")
        elif shade == "partial_shade":
            score += 10
            reasons.append("Partial shade")
        elif shade == "heavy_shade":
            score -= 15
            reasons.append("Heavy shade")

        if lead.wants_battery:
            score += 8
            reasons.append("Battery interest")

        if lead.phone:
            score += 5
            reasons.append("Phone provided")
        if lead.email:
            score += 5
            reasons.append("Email provided")
        if lead.address:
            score += 5
            reasons.append("Address provided")

        if not lead.homeowner:
            return QualificationResult(score=max(score, 0), status=LeadStatus.disqualified, temperature=LeadTemperature.dead, reason=", ".join(reasons))

        if score >= 80:
            return QualificationResult(score=score, status=LeadStatus.qualified, temperature=LeadTemperature.hot, reason=", ".join(reasons))
        if score >= 55:
            return QualificationResult(score=score, status=LeadStatus.qualified, temperature=LeadTemperature.warm, reason=", ".join(reasons))
        if score >= 30:
            return QualificationResult(score=score, status=LeadStatus.nurture, temperature=LeadTemperature.cold, reason=", ".join(reasons))
        return QualificationResult(score=score, status=LeadStatus.disqualified, temperature=LeadTemperature.dead, reason=", ".join(reasons))


class MessageBuilder:
    @staticmethod
    def first_name(lead: Lead) -> str:
        return lead.full_name.strip().split()[0].title()

    @staticmethod
    def sms_ack(lead: Lead) -> str:
        return (
            f"Hi {MessageBuilder.first_name(lead)}, this is {settings.company_name}. "
            "We received your solar request and are reviewing your home details now. "
            f"Reply here with a recent electric bill or call {settings.support_phone} to speed things up."
        )

    @staticmethod
    def email_ack_subject(lead: Lead) -> str:
        return f"We received your solar request, {MessageBuilder.first_name(lead)}"

    @staticmethod
    def email_ack(lead: Lead) -> str:
        utility = lead.utility_provider or "your utility"
        bill = f" around ${lead.average_bill:.0f}/mo" if lead.average_bill is not None else ""
        return (
            f"Hi {MessageBuilder.first_name(lead)},\n\n"
            f"Thanks for reaching out to {settings.company_name}. We received your solar inquiry"
            f" for {utility}{bill}.\n\n"
            "Next steps:\n"
            "1. We review your roof and bill profile\n"
            "2. We estimate savings and system fit\n"
            "3. We help you book a consultation\n\n"
            f"Questions? Reply to this email or call {settings.support_phone}.\n\n"
            f"- {settings.company_name}"
        )

    @staticmethod
    def hot_followup_sms(lead: Lead) -> str:
        return (
            f"Hi {MessageBuilder.first_name(lead)}, you look like a strong fit for solar based on the info submitted. "
            "Want me to reserve a consultation slot for you this week?"
        )

    @staticmethod
    def warm_followup_sms(lead: Lead) -> str:
        return (
            f"Hi {MessageBuilder.first_name(lead)}, following up on your solar request. "
            "I can help you compare your current bill against a custom solar option whenever you're ready."
        )

    @staticmethod
    def cold_nurture_sms(lead: Lead) -> str:
        return (
            f"Hi {MessageBuilder.first_name(lead)}, thanks again for your solar interest. "
            "If you'd like, send over your average electric bill and I can help estimate whether it makes sense to explore further."
        )

    @staticmethod
    def disqualified_sms(lead: Lead) -> str:
        return (
            f"Hi {MessageBuilder.first_name(lead)}, thanks for reaching out to {settings.company_name}. "
            "Based on the information submitted, solar may not be the best fit right now, but we’re happy to re-check later if anything changes."
        )

    @staticmethod
    def internal_call_task(lead: Lead) -> str:
        utility = lead.utility_provider or "Unknown utility"
        bill = f"${lead.average_bill:.0f}" if lead.average_bill is not None else "Unknown bill"
        return (
            f"Call {lead.full_name}. Score={lead.score}. Temp={lead.temperature.value}. "
            f"Utility={utility}. Avg bill={bill}. Homeowner={lead.homeowner}. "
            f"Shade={lead.shade_status}. Battery={lead.wants_battery}. Pref={lead.appointment_preference or 'None'}."
        )


class TaskFactory:
    @staticmethod
    def build_for_lead(lead: Lead) -> list[AutomationTask]:
        now = datetime.utcnow()
        tasks: list[AutomationTask] = []

        if lead.phone:
            tasks.append(
                AutomationTask(
                    lead_id=lead.id,
                    channel=TaskChannel.sms,
                    task_type="instant_ack_sms",
                    body=MessageBuilder.sms_ack(lead),
                    run_at=now,
                )
            )

        if lead.email:
            tasks.append(
                AutomationTask(
                    lead_id=lead.id,
                    channel=TaskChannel.email,
                    task_type="instant_ack_email",
                    subject=MessageBuilder.email_ack_subject(lead),
                    body=MessageBuilder.email_ack(lead),
                    run_at=now,
                )
            )

        if lead.status == LeadStatus.qualified and lead.temperature == LeadTemperature.hot:
            tasks.extend(
                [
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.internal,
                        task_type="call_hot_lead",
                        body=MessageBuilder.internal_call_task(lead),
                        run_at=now + timedelta(minutes=15),
                    ),
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.sms,
                        task_type="hot_followup_sms",
                        body=MessageBuilder.hot_followup_sms(lead),
                        run_at=now + timedelta(hours=2),
                    ) if lead.phone else None,
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.sms,
                        task_type="hot_reminder_sms",
                        body="Just checking back in on your solar request. I can help get your consultation scheduled.",
                        run_at=now + timedelta(days=1),
                    ) if lead.phone else None,
                ]
            )
        elif lead.status == LeadStatus.qualified and lead.temperature == LeadTemperature.warm:
            tasks.extend(
                [
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.internal,
                        task_type="call_warm_lead",
                        body=MessageBuilder.internal_call_task(lead),
                        run_at=now + timedelta(hours=1),
                    ),
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.sms,
                        task_type="warm_followup_sms",
                        body=MessageBuilder.warm_followup_sms(lead),
                        run_at=now + timedelta(days=1),
                    ) if lead.phone else None,
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.email,
                        task_type="warm_followup_email",
                        subject="Still interested in a solar savings review?",
                        body=(
                            f"Hi {MessageBuilder.first_name(lead)},\n\n"
                            "We can still prepare a personalized solar savings review for your home. "
                            "Reply with your latest electric bill or your best time for a quick consultation.\n\n"
                            f"- {settings.company_name}"
                        ),
                        run_at=now + timedelta(days=3),
                    ) if lead.email else None,
                ]
            )
        elif lead.status == LeadStatus.nurture:
            tasks.extend(
                [
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.sms,
                        task_type="cold_nurture_sms",
                        body=MessageBuilder.cold_nurture_sms(lead),
                        run_at=now + timedelta(days=2),
                    ) if lead.phone else None,
                    AutomationTask(
                        lead_id=lead.id,
                        channel=TaskChannel.email,
                        task_type="cold_nurture_email",
                        subject="Quick question about your electric bill",
                        body=(
                            f"Hi {MessageBuilder.first_name(lead)},\n\n"
                            "To see whether solar makes sense, the most helpful next step is reviewing your average electric bill. "
                            "Reply with a recent statement and we can take it from there.\n\n"
                            f"- {settings.company_name}"
                        ),
                        run_at=now + timedelta(days=5),
                    ) if lead.email else None,
                ]
            )
        else:
            tasks.append(
                AutomationTask(
                    lead_id=lead.id,
                    channel=TaskChannel.sms if lead.phone else TaskChannel.email if lead.email else TaskChannel.internal,
                    task_type="disqualified_notice",
                    subject="Update on your solar request" if lead.email and not lead.phone else None,
                    body=MessageBuilder.disqualified_sms(lead) if lead.phone or not lead.email else "Thanks for reaching out. Solar may not be a fit right now based on the details submitted.",
                    run_at=now + timedelta(minutes=5),
                )
            )

        return [task for task in tasks if task is not None]


class AutomationService:
    def __init__(self) -> None:
        self.provider = get_notification_provider()

    def create_lead_tasks(self, db: Session, lead: Lead) -> list[AutomationTask]:
        tasks = TaskFactory.build_for_lead(lead)
        db.add_all(tasks)
        db.commit()
        for task in tasks:
            db.refresh(task)
        return tasks

    def process_due_tasks(self, db: Session) -> dict[str, int]:
        now = datetime.utcnow()
        due_tasks = db.scalars(
            select(AutomationTask)
            .where(AutomationTask.status == TaskStatus.pending)
            .where(AutomationTask.run_at <= now)
            .order_by(AutomationTask.run_at.asc())
        ).all()

        results = {"processed": 0, "sent": 0, "failed": 0, "skipped": 0}

        for task in due_tasks:
            results["processed"] += 1
            lead = task.lead
            try:
                if task.channel == TaskChannel.sms:
                    if not lead.phone:
                        task.status = TaskStatus.skipped
                        task.result_message = "No phone number available"
                        results["skipped"] += 1
                    else:
                        result = self.provider.send_sms(lead.phone, task.body)
                        task.status = TaskStatus.sent
                        task.result_message = result
                        results["sent"] += 1
                elif task.channel == TaskChannel.email:
                    if not lead.email:
                        task.status = TaskStatus.skipped
                        task.result_message = "No email available"
                        results["skipped"] += 1
                    else:
                        result = self.provider.send_email(lead.email, task.subject or "Message from solar team", task.body)
                        task.status = TaskStatus.sent
                        task.result_message = result
                        results["sent"] += 1
                else:
                    task.status = TaskStatus.sent
                    task.result_message = f"Internal task created: {task.body}"
                    results["sent"] += 1
                task.processed_at = datetime.utcnow()
            except Exception as exc:  # pragma: no cover
                task.status = TaskStatus.failed
                task.result_message = str(exc)
                task.processed_at = datetime.utcnow()
                results["failed"] += 1

        db.commit()
        return results
