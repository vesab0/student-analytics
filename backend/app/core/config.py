from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    postgres_user: str
    postgres_password: str
    postgres_db: str
    postgres_host: str = "db"
    postgres_port: int = 5432

    redis_url: str = "redis://redis:6379/0"

    kafka_bootstrap_servers: str = "kafka:9092"
    answers_topic: str = "answers"

    secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    login_max_attempts: int = 5
    login_window_seconds: int = 900

    public_max_requests: int = 300
    public_window_seconds: int = 60
    help_max_requests: int = 40
    help_window_seconds: int = 600

    app_url: str = "http://localhost:8080"
    brevo_smtp_login: str = ""
    brevo_api_key: str = ""
    email_from: str = ""
    invite_expire_days: int = 7

    upload_dir: str = "/code/uploads"
    max_upload_bytes: int = 4 * 1024**3

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


settings = Settings()
