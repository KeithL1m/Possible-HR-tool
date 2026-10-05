import logging

logger = logging.getLogger("app.email")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(_handler)


def send_temporary_password_email(*, to_email: str, temporary_password: str) -> None:
    """No real email provider is configured yet — this logs what would have
    been sent instead of delivering it. Swap this implementation for a real
    provider (SMTP/SendGrid/SES) later without changing any caller; once that
    exists, stop also returning the plaintext password from the API (see
    user_service.create_user), since at that point email is the one place
    the secret should travel.
    """
    logger.info(
        "\n--- SIMULATED EMAIL -----------------------------------\n"
        "To: %s\n"
        "Subject: Your HR Tool account is ready\n"
        "\n"
        "An account was created for you. Temporary password: %s\n"
        "You'll be asked to set a new password on first login.\n"
        "---------------------------------------------------------",
        to_email,
        temporary_password,
    )


def send_password_reset_email(*, to_email: str, reset_token: str) -> None:
    """Simulated, same as send_temporary_password_email above."""
    logger.info(
        "\n--- SIMULATED EMAIL -----------------------------------\n"
        "To: %s\n"
        "Subject: Reset your HR Tool password\n"
        "\n"
        "A password reset was requested for this account. Reset token: %s\n"
        "This token expires in 1 hour and can only be used once.\n"
        "If you didn't request this, you can ignore this email.\n"
        "---------------------------------------------------------",
        to_email,
        reset_token,
    )


def send_verification_email(*, to_email: str, verification_token: str) -> None:
    """Simulated, same as send_temporary_password_email above."""
    logger.info(
        "\n--- SIMULATED EMAIL -----------------------------------\n"
        "To: %s\n"
        "Subject: Verify your email address\n"
        "\n"
        "Please confirm this email address. Verification token: %s\n"
        "---------------------------------------------------------",
        to_email,
        verification_token,
    )
