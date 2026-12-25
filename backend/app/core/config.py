from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    environment: str = "development"

    database_url: str
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 14
    mfa_challenge_expire_minutes: int = 5
    trusted_device_expire_days: int = 30

    bootstrap_setup_token: str

    # comma-separated origins the frontend is served from, e.g. "http://localhost:5173"
    cors_origins: str = "http://localhost:5173"

    # Per-account lockout: after this many consecutive wrong passwords, the
    # account is locked for the given duration regardless of which IP is
    # trying — catches a distributed attack against one account.
    login_lockout_threshold: int = 5
    login_lockout_duration_minutes: int = 15

    # Per-IP rate limiting: catches scripted abuse from one source, separate
    # from the account-specific lockout above.
    login_rate_limit_max: int = 10
    login_rate_limit_window_minutes: int = 15
    email_rate_limit_max: int = 5
    email_rate_limit_window_minutes: int = 60

    # Email delivery. "simulated" (default) keeps the existing console-log +
    # Dev Mailbox behavior untouched — this is what the automated test suite
    # runs against, since it can't depend on a real network call. "smtp"
    # sends for real via smtp_username/smtp_password (a Gmail address + App
    # Password, not the account's real password).
    email_provider: str = "simulated"
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    email_from_address: str | None = None

    # Used to build real clickable links in emails (e.g. the password-reset
    # link) — the simulated path never needed this since nothing had to be
    # clickable from a console log or the Dev Mailbox.
    frontend_base_url: str = "http://localhost:5173"

    # httpOnly auth cookies, issued alongside the existing JSON-body tokens
    # during the migration (see feedback/deferred_scope_auth_security memory)
    # — not read by the backend yet. Secure works over plain http://localhost
    # in Chrome/Firefox (treated as a secure context), so this can stay True
    # even in local dev without needing TLS; only Safari would reject it.
    cookie_secure: bool = True
    cookie_samesite: str = "lax"

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
