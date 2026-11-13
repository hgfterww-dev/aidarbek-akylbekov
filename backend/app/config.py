from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://fixflow:fixflow@127.0.0.1:5432/fixflow"
    session_ttl_minutes: int = 720
    session_cookie_name: str = "fixflow_session"
    csrf_cookie_name: str = "fixflow_csrf"
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    login_window_minutes: int = 15
    login_max_failures_per_email: int = 5
    login_max_failures_per_ip: int = 30
    cookie_secure: bool = False
    log_level: str = "INFO"
    upload_dir: str = "uploads"
    max_upload_bytes: int = 10 * 1024 * 1024
    max_body_bytes: int = 11 * 1024 * 1024


settings = Settings()
