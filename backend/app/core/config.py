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

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
