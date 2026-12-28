from pathlib import Path

from fastapi_mail import ConnectionConfig
from pydantic_settings import BaseSettings, SettingsConfigDict

class MailSettings(BaseSettings):
    mail_username: str
    mail_password: str
    mail_from: str
    mail_port: int
    mail_server: str
    
    model_config = SettingsConfigDict(env_file='.env', extra='ignore', env_file_encoding='utf-8')
    
mail_settings = MailSettings()

mail_conf = ConnectionConfig(
    MAIL_USERNAME=mail_settings.mail_username,
    MAIL_PASSWORD=mail_settings.mail_password,
    MAIL_FROM=mail_settings.mail_from,
    MAIL_PORT=mail_settings.mail_port,
    MAIL_SERVER=mail_settings.mail_server,
    MAIL_FROM_NAME="Contact Server",
    MAIL_STARTTLS=False,
    MAIL_SSL_TLS=True,
    USE_CREDENTIALS=True,
    VALIDATE_CERTS=True,
    TEMPLATE_FOLDER=Path(__file__).parent.parent/ 'services' / 'templates',
)