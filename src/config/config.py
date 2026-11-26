from datetime import timedelta

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE: timedelta = timedelta(minutes=15)
    REFRESH_TOKEN_EXPIRE: timedelta = timedelta(days=7)
    
    model_config = SettingsConfigDict(env_file='.env', extra='ignore', env_file_encoding='utf-8')
    
    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("SECRET_KEY must not be empty.")
        return value
        
settings = Settings()