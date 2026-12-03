from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://guestbook:guestbook@db:5432/guestbook"
    log_level: str = "INFO"

    class Config:
        env_file = ".env"


settings = Settings()
