from fastapi_mail import FastMail, MessageSchema, MessageType
from fastapi_mail.errors import ConnectionErrors
from pydantic import EmailStr
from src.services.auth import create_email_token, create_password_token
from src.config.mail_config import mail_conf
import logging
from enum import Enum


class EmailType(Enum):
    CONFIRM_EMAIL = 'confirm_email'
    RESET_PASSWORD = 'reset_password'

logger = logging.getLogger(__name__)

EMAIL_TEMPLATES = {
    EmailType.CONFIRM_EMAIL: {
        'title': "Confirm your email",
        'template_name': "email_template.html",
        'create_token': create_email_token
    },
    EmailType.RESET_PASSWORD: {
        'title': "Password reset",
        'template_name': "password_template.html",
        'create_token': create_password_token
    } 
}


def create_message(email: EmailStr, title: str, token: str, first_name: str, last_name: str, host: str):
    message = MessageSchema(
            subject=title,
            recipients=[email],
            template_body={"host": host, "first_name": first_name, "last_name": last_name, "token": token},
            subtype=MessageType.html
        )
    return message


async def send_email(email_type: EmailType, email: EmailStr, first_name: str, last_name: str, host: str):    
    try:
        config = EMAIL_TEMPLATES[email_type]
        message = create_message(
            email, 
            config['title'], 
            config['create_token']({"sub": email}), 
            first_name, 
            last_name, 
            host
        )
        fm = FastMail(mail_conf)
        await fm.send_message(message, template_name=config['template_name'])
    except ConnectionErrors as err:
        logger.exception("Email sending failed: %s", err)
        
        