from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.config import settings

logger = logging.getLogger(__name__)

try:
    from twilio.rest import Client as TwilioClient
except Exception:  # pragma: no cover
    TwilioClient = None


class NotificationProvider:
    def send_sms(self, to_number: str, body: str) -> str:
        raise NotImplementedError

    def send_email(self, to_email: str, subject: str, body: str) -> str:
        raise NotImplementedError


class ConsoleNotificationProvider(NotificationProvider):
    def send_sms(self, to_number: str, body: str) -> str:
        logger.info("[SMS] -> %s\n%s", to_number, body)
        return "console_sms_sent"

    def send_email(self, to_email: str, subject: str, body: str) -> str:
        logger.info("[EMAIL] -> %s | %s\n%s", to_email, subject, body)
        return "console_email_sent"


class TwilioSMTPNotificationProvider(NotificationProvider):
    def __init__(self) -> None:
        self.twilio_client = None
        if settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_from_number and TwilioClient:
            self.twilio_client = TwilioClient(settings.twilio_account_sid, settings.twilio_auth_token)

    def send_sms(self, to_number: str, body: str) -> str:
        if not self.twilio_client or not settings.twilio_from_number:
            raise RuntimeError("Twilio is not configured")
        message = self.twilio_client.messages.create(
            body=body,
            from_=settings.twilio_from_number,
            to=to_number,
        )
        return f"twilio_sid:{message.sid}"

    def send_email(self, to_email: str, subject: str, body: str) -> str:
        if not all([settings.smtp_host, settings.smtp_username, settings.smtp_password, settings.smtp_from_email]):
            raise RuntimeError("SMTP is not configured")

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from_email
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.starttls()
            server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(msg)
        return "smtp_sent"



def get_notification_provider() -> NotificationProvider:
    if (
        settings.twilio_account_sid
        or settings.smtp_host
    ):
        return TwilioSMTPNotificationProvider()
    return ConsoleNotificationProvider()
