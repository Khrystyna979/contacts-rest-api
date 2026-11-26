from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Security, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy.ext.asyncio import AsyncSession
from src.db.models import User
from src.db.db import get_db
from src.repository import users as repository_users
from src.config.config import settings

ACCESS_SCOPE = "access_token"
REFRESH_SCOPE = "refresh_token"

security = HTTPBearer()
BearerCredentials = Annotated[HTTPAuthorizationCredentials, Security(security)]
password_hash = PasswordHash.recommended()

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

def credentials_exception() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )    
    
def decode_token(token: str, expected_scope: str) -> dict:
    try:
        payload = jwt.decode(
            token, 
            settings.SECRET_KEY, 
            algorithms=[settings.ALGORITHM], 
            options={'require': ['exp', 'sub', 'scope']}
        )
    except InvalidTokenError:
        raise credentials_exception()
    
    if payload['scope'] != expected_scope:
        raise credentials_exception()
    
    return payload

def get_email_from_refresh_token(refresh_token: str):
    payload = decode_token(refresh_token, REFRESH_SCOPE)
    return payload['sub']

async def get_current_user(
    credentials: BearerCredentials,
    db: Annotated[AsyncSession, Depends(get_db)]
) -> User:
    token = credentials.credentials
    payload = decode_token(token, ACCESS_SCOPE)
    user = await repository_users.get_user_by_email(payload['sub'], db)
    
    if user is None:
        raise credentials_exception()
    
    return user

