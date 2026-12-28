from datetime import datetime, timedelta, timezone
from typing import Annotated
import logging
import jwt
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy.ext.asyncio import AsyncSession
from src.db.models import User
from src.db.db import get_db
from src.repository import users as repository_users
from src.config.config import settings
from src.schemas.users import UserDb
from src.config.redis import redis_client
from redis.exceptions import RedisError


ACCESS_SCOPE = 'access_token'
REFRESH_SCOPE = 'refresh_token'
EMAIL_SCOPE = 'email_token'
PASSWORD_SCOPE = 'password_token'
USER_CACHE_TTL = 900

security = HTTPBearer()
BearerCredentials = Annotated[HTTPAuthorizationCredentials, Security(security)]
password_hash = PasswordHash.recommended()

logger = logging.getLogger(__name__)

class TokenValidationError(Exception):
    ...
    
def credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    ) 

class Hash:
    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        return password_hash.verify(plain_password, hashed_password)

    def get_password_hash(self, password: str) -> str:
        return password_hash.hash(password)
    
def create_token(data: dict, scope: str, expires_delta: timedelta) -> str:
    now = datetime.now(timezone.utc)
    to_encode = data.copy()
    to_encode.update({'iat': now, 'exp': now + expires_delta, 'scope': scope})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)

def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    if expires_delta is None:
        expires_delta = settings.ACCESS_TOKEN_EXPIRE
    return create_token(data, ACCESS_SCOPE, expires_delta)
    
def create_refresh_token(data: dict, expires_delta: timedelta | None = None) -> str:
    if expires_delta is None:
        expires_delta = settings.REFRESH_TOKEN_EXPIRE
    return create_token(data, REFRESH_SCOPE, expires_delta)

def create_email_token(data: dict, expires_delta: timedelta | None = None) -> str:
    if expires_delta is None:
        expires_delta = settings.EMAIL_TOKEN_EXPIRE
    return create_token(data, EMAIL_SCOPE, expires_delta)   

def create_password_token(data: dict, expires_delta: timedelta | None = None) -> str:
    if expires_delta is None:
        expires_delta = settings.PASSWORD_TOKEN_EXPIRE
    return create_token(data, PASSWORD_SCOPE, expires_delta)   
    
def decode_token(token: str, expected_scope: str) -> dict:
    try:
        payload = jwt.decode(
            token, 
            settings.SECRET_KEY, 
            algorithms=[settings.ALGORITHM], 
            options={'require': ['exp', 'sub', 'scope']}
        )
    except InvalidTokenError as e:
        raise TokenValidationError("Invalid or expired token") from e
    
    if payload['scope'] != expected_scope:
        raise TokenValidationError("Wrong token scope")
    
    return payload

def get_email_from_refresh_token(refresh_token: str) -> str:
    try:
        payload = decode_token(refresh_token, REFRESH_SCOPE)
    except TokenValidationError:
        raise credentials_exception()    
    return payload['sub']

def get_email_from_email_token(email_token: str) -> str:
    try:
        payload = decode_token(email_token, EMAIL_SCOPE)
    except TokenValidationError:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail='Invalid token for email verification'
        )
    return payload['sub']

def _user_key(email: str) -> str:
    return f"user:{email}"

async def get_current_user(
    credentials: BearerCredentials,
    db: Annotated[AsyncSession, Depends(get_db)]) -> UserDb:
    
    token = credentials.credentials
    try:
        payload = decode_token(token, ACCESS_SCOPE)
    except TokenValidationError:
        raise credentials_exception()
    
    email = payload.get('sub')
    key = _user_key(email)
    
    try: 
        cached = await redis_client.get(key)
    except RedisError as e:
        logger.warning("Redis unavailable on get: %s", e)
        cached = None
    
    if cached is not None:
        return UserDb.model_validate_json(cached)
    
    user = await repository_users.get_user_by_email(email, db)
    
    if user is None:
        raise credentials_exception()
    
    user_data = UserDb.model_validate(user)
    
    try:
        await redis_client.set(key, user_data.model_dump_json(), ex=USER_CACHE_TTL)
    except RedisError as e:
        logger.warning("Redis unavailable on set: %s", e)
    
    return user_data

async def invalidate_user_cache(email: str) -> None:
    try:
        await redis_client.delete(_user_key(email))
    except RedisError as err:
        logger.warning("Redis unavailable on delete: %s", err)

async def issue_tokens(user: User, db: AsyncSession) -> dict:
    access_token = create_access_token(data={'sub': user.email})
    refresh_token = create_refresh_token(data={'sub': user.email})
    await repository_users.update_token(user, refresh_token, db)
    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'token_type': 'bearer',
    }
    
    
async def user_identifier(request: Request) -> str:
    client_ip = request.client.host if request.client else 'unknown'
    ip_key = f'ip:{client_ip}'

    auth_header = request.headers.get('Authorization')
    if auth_header is None:
        return ip_key

    scheme, _, token = auth_header.partition(' ')
    token = token.strip()
    if scheme.lower() != 'bearer' or not token:
        return ip_key

    try:
        payload = decode_token(token, ACCESS_SCOPE)
    except TokenValidationError:
        return ip_key

    return f'user:{payload["sub"]}'