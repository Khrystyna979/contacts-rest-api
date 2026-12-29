from datetime import timedelta
import cloudinary
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    DATABASE_URL: str
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE: timedelta = timedelta(minutes=15)
    REFRESH_TOKEN_EXPIRE: timedelta = timedelta(days=7)
    EMAIL_TOKEN_EXPIRE: timedelta = timedelta(hours=24)
    PASSWORD_TOKEN_EXPIRE: timedelta = timedelta(minutes=30)
    REDIS_HOST: str = 'localhost'
    REDIS_PORT: int = 6379
    CORS_ORIGIN : str
    MIN_PASSWORD_LEN: int = 8
    MAX_PASSWORD_LEN: int = 64
    DB_ECHO: bool = False
    cloudinary_name: str
    cloudinary_api_key: str
    cloudinary_api_secret: str
    
    model_config = SettingsConfigDict(env_file='.env', extra='ignore', env_file_encoding='utf-8')
    
    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("SECRET_KEY must not be empty.")
        return value
        
settings = Settings()

image_config = cloudinary.config(
        cloud_name=settings.cloudinary_name,
        api_key=settings.cloudinary_api_key,
        api_secret=settings.cloudinary_api_secret,
        secure=True
    )