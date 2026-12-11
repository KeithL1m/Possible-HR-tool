import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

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


def _dispatch(*, to_email: str, subject: str, body: str) -> None:
    """"simulated" (default): just logs what would have been sent — this is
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


def send_temporary_password_email(*, to_email: str, temporary_password: str) -> None:
    # This is the one place the secret travels now — POST /users no longer
    # also returns it in the API response (see user_service.create_user).
    _dispatch(
        to_email=to_email,
        subject="Your HR Tool account is ready",
        body=(
            f"An account was created for you. Temporary password: {temporary_password}\n"
            "You'll be asked to set a new password on first login."
        ),
    )


def send_password_reset_email(*, to_email: str, reset_token: str) -> None:
    _dispatch(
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


def send_verification_email(*, to_email: str, verification_token: str) -> None:
    _dispatch(
        to_email=to_email,
        subject="Verify your email address",
        body=f"Please confirm this email address. Verification token: {verification_token}",
    )


# Where the relevant entity actually lives in the app, so a notification
# email can link straight back to it instead of just the dashboard.
_ENTITY_TYPE_PATHS = {
    "leave_request": "/leave",
    "overtime_request": "/attendance",
}


def send_notification_email(*, to_email: str, subject: str, message: str, entity_type: str) -> None:
    """Email counterpart to an in-app Notification — same message text, same
    four trigger points (leave/overtime submitted or decided), called
    alongside the Notification row rather than as a separate thing callers
    have to remember."""
    path = _ENTITY_TYPE_PATHS.get(entity_type, "/dashboard")
    _dispatch(
        to_email=to_email,
        subject=subject,
        body=f"{message}\n\n{settings.frontend_base_url}{path}",
    )
