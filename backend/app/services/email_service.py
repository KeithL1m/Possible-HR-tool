import logging
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.sent_email import SentEmail

logger = logging.getLogger("app.email")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)


async def _dispatch(
    db: AsyncSession, *, org_id: uuid.UUID, to_email: str, subject: str, body: str
) -> None:
    """No real email provider is configured yet — this logs what would have
    been sent and saves it for the in-app Dev Mailbox, instead of actually
    delivering it. Swap this implementation for a real provider (SMTP/
    SendGrid/SES) later without changing any caller — and once that exists,
    delete the Dev Mailbox page/endpoint entirely rather than keeping it
    around, since it exposes live reset/verification tokens.
    """
    logger.info(
        "\n--- SIMULATED EMAIL -----------------------------------\n"
        "To: %s\n"
        "Subject: %s\n"
        "\n"
        "%s\n"
        "---------------------------------------------------------",
        to_email,
        subject,
        body,
    )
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
            f"A password reset was requested for this account. Reset token: {reset_token}\n"
            "This token expires in 1 hour and can only be used once.\n"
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
