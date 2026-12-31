import logging
from dataclasses import dataclass

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class OutgoingEmail:
    to_email: str
    subject: str
    kind: str
    token: str | None = None


class EmailService:
    """Safe email delivery abstraction.

    In development/test, emails are captured in memory (never logged in production).
    Replace with SMTP / SES / SendGrid provider for production delivery.
    """

    def __init__(self) -> None:
        self._dev_outbox: list[OutgoingEmail] = []

    def send_password_reset(self, to_email: str, reset_token: str) -> None:
        settings = get_settings()
        if settings.environment in ("development", "test"):
            self._dev_outbox.append(
                OutgoingEmail(
                    to_email=to_email,
                    subject="Reset your EL FARIDA CONSTRUCTION password",
                    kind="password_reset",
                    token=reset_token,
                )
            )
            logger.info("Password reset email queued (dev/test mode)")
        else:
            # Production provider hook — intentionally never logs raw tokens.
            logger.info("Password reset email dispatch requested")

    def send_company_invitation(
        self, to_email: str, company_name: str, invitation_token: str
    ) -> None:
        settings = get_settings()
        if settings.environment in ("development", "test"):
            self._dev_outbox.append(
                OutgoingEmail(
                    to_email=to_email,
                    subject=f"Invitation to join {company_name}",
                    kind="company_invitation",
                    token=invitation_token,
                )
            )
            logger.info("Company invitation email queued (dev/test mode)")
        else:
            logger.info("Company invitation email dispatch requested")

    def pop_dev_outbox(self) -> list[OutgoingEmail]:
        items = list(self._dev_outbox)
        self._dev_outbox.clear()
        return items

    def get_last_token_for(self, to_email: str, kind: str) -> str | None:
        settings = get_settings()
        if settings.environment not in ("development", "test"):
            return None
        normalized = to_email.strip().lower()
        for entry in reversed(self._dev_outbox):
            if entry.to_email == normalized and entry.kind == kind:
                return entry.token
        return None


email_service = EmailService()
