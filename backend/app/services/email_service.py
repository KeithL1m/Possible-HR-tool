import logging
import smtplib
import uuid
from email.message import EmailMessage

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.sent_email import SentEmail

logger = logging.getLogger("app.email")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)


def _send_via_smtp(*, to_email: str, subject: str, body: str) -> None:
    message = EmailMessage()
    message["From"] = settings.email_from_address or settings.smtp_username
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(body)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
        server.starttls()
        server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(message)


async def _dispatch(
    db: AsyncSession, *, org_id: uuid.UUID, to_email: str, subject: str, body: str
) -> None:
    """"simulated" (default): logs what would have been sent and saves it
    for the in-app Dev Mailbox instead of actually delivering it — this is
    what the automated test suite runs against, since it can't depend on a
    real network call. "smtp": also actually sends it via Gmail SMTP.

    A real-send failure is logged, not raised — forgot-password in
    particular must always return 204 regardless (anti-enumeration), and a
    transient SMTP hiccup shouldn't turn into a 500 for the caller either way.
    """
    logger.info(
        "\n--- %s EMAIL -----------------------------------\n"
        "To: %s\n"
        "Subject: %s\n"
        "\n"
        "%s\n"
        "---------------------------------------------------------",
        "SIMULATED" if settings.email_provider == "simulated" else "REAL",
        to_email,
        subject,
        body,
    )

    if settings.email_provider == "smtp":
        try:
            _send_via_smtp(to_email=to_email, subject=subject, body=body)
        except Exception:
            logger.exception("Failed to send real email to %s", to_email)

    db.add(SentEmail(org_id=org_id, to_email=to_email, subject=subject, body=body))
    await db.commit()


async def send_temporary_password_email(
    db: AsyncSession, *, org_id: uuid.UUID, to_email: str, temporary_password: str
) -> None:
    # Once a real provider is wired up, stop also returning the plaintext
    # password from the API (see user_service.create_user), since at that
    # point email is the one place the secret should travel.
    await _dispatch(
        db,
        org_id=org_id,
        to_email=to_email,
        subject="Your HR Tool account is ready",
        body=(
            f"An account was created for you. Temporary password: {temporary_password}\n"
            "You'll be asked to set a new password on first login."
        ),
    )


async def send_password_reset_email(
    db: AsyncSession, *, org_id: uuid.UUID, to_email: str, reset_token: str
) -> None:
    await _dispatch(
        db,
        org_id=org_id,
        to_email=to_email,
        subject="Reset your HR Tool password",
        body=(
            "A password reset was requested for this account. Click the link below to "
            "choose a new password:\n\n"
            f"{settings.frontend_base_url}/reset-password?token={reset_token}\n\n"
            f"Reset token: {reset_token}\n"
            "This link expires in 1 hour and can only be used once.\n"
            "If you didn't request this, you can ignore this email."
        ),
    )


async def send_verification_email(
    db: AsyncSession, *, org_id: uuid.UUID, to_email: str, verification_token: str
) -> None:
    await _dispatch(
        db,
        org_id=org_id,
        to_email=to_email,
        subject="Verify your email address",
        body=f"Please confirm this email address. Verification token: {verification_token}",
    )


async def list_sent_emails(
    db: AsyncSession, *, org_id: uuid.UUID, limit: int = 50
) -> list[SentEmail]:
    """Backs the Dev Mailbox page — DEV ONLY, see the module docstring note
    on SentEmail."""
    result = await db.execute(
        select(SentEmail)
        .where(SentEmail.org_id == org_id)
        .order_by(SentEmail.created_at.desc())
        .limit(limit)
    )
    return list(result.scalars().all())
