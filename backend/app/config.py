from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "sqlite:///./traceesg.db"
    secret_key: str = "change-me-in-production"
    token_minutes: int = 720
    upload_dir: str = "./uploads"
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 25
    scrape_delay_seconds: float = 1.0


settings = Settings()
