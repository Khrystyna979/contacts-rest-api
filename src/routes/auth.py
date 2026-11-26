from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Security, status
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from src.services.auth import (
    Hash, 
    create_access_token, 
    create_refresh_token,  
    get_email_from_refresh_token
)
from src.repository import users as repository_users
from src.db.db import get_db
from src.db.models import User
from src.schemas.users import UserResponse, TokenModel, UserModel, UserLogin

router = APIRouter(prefix='/auth', tags=["auth"])

hash_handler = Hash()
security = HTTPBearer()

DbSession = Annotated[AsyncSession, Depends(get_db)]
RefreshCredentials = Annotated[HTTPAuthorizationCredentials, Security(security)]

async def issue_tokens(user: User, db: AsyncSession) -> dict:
    access_token = create_access_token(data={'sub': user.email})
    refresh_token = create_refresh_token(data={'sub': user.email})
    await repository_users.update_token(user, refresh_token, db)
    return {
        'access_token': access_token,
        'refresh_token': refresh_token,
        'token_type': 'bearer',
    }
    
@router.post('/signup', response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(body: UserModel, db: DbSession):
    exist_user = await repository_users.get_user_by_email(body.email, db)
    if exist_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, 
            detail='Account already exist' 
        )
    hashed_pasword = hash_handler.get_password_hash(body.password)
    body.password = hashed_pasword
    created_user = await repository_users.create_user(body, db)
    return {'user': created_user}

@router.post('/login', response_model=TokenModel)
async def login_user(body: UserLogin, db: DbSession):
    user = await repository_users.get_user_by_email(body.email, db)
    if not user or not hash_handler.verify_password(body.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid email or password'
        )

    return await issue_tokens(user, db)

@router.post('/refresh_token', response_model=TokenModel)
async def refresh_token(credentials: RefreshCredentials, db: DbSession):
    token = credentials.credentials
    email = get_email_from_refresh_token(token)
    user = await repository_users.get_user_by_email(email, db)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid refresh token'
        )
    if user.refresh_token != token:
        await repository_users.update_token(user, None, db)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid refresh token'
            )
        
    return await issue_tokens(user, db)
    