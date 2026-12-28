from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status, BackgroundTasks
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession
from src.services.email import send_email, EmailType
from src.services.auth import (
    Hash, 
    BearerCredentials, 
    get_email_from_refresh_token,
    get_email_from_email_token,
    issue_tokens,
    PASSWORD_SCOPE,
    decode_token,
    TokenValidationError, 
    invalidate_user_cache
)
from src.repository import users as repository_users
from src.db.db import get_db
from src.schemas.users import RequestEmail, UserResponse, TokenModel, UserModel, UserLogin
from src.config.config import settings

router = APIRouter(prefix='/auth', tags=["auth"])

hash_handler = Hash()
DbSession = Annotated[AsyncSession, Depends(get_db)]
templates = Jinja2Templates(directory=Path(__file__).parent.parent / 'templates')
    
@router.post('/signup', response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def create_user(body: UserModel, background_tasks: BackgroundTasks, request: Request,  db: DbSession):
    exist_user = await repository_users.get_user_by_email(body.email, db)
    if exist_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, 
            detail='Account already exist' 
        )
    hashed_password = hash_handler.get_password_hash(body.password)
    created_user = await repository_users.create_user(body, hashed_password, db)
    background_tasks.add_task(send_email, EmailType.CONFIRM_EMAIL, created_user.email, created_user.first_name, created_user.last_name, str(request.base_url))
    return {"user": created_user, "detail": "User successfully created. Check your email for confirmation."}


@router.post('/login', response_model=TokenModel)
async def login_user(body: UserLogin, db: DbSession):
    user = await repository_users.get_user_by_email(body.email, db)
    if not user or not hash_handler.verify_password(body.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Invalid email or password'
        )
    if not user.confirmed:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail='Email not confirmed'
        )

    return await issue_tokens(user, db)


@router.post('/refresh_token', response_model=TokenModel)
async def refresh_token(credentials: BearerCredentials, db: DbSession):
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


@router.get('/confirmed_email/{token}')
async def confirmed_email(token: str, db: DbSession):
    email = get_email_from_email_token(token)
    user = await repository_users.get_user_by_email(email, db)
    if user is None:
        raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification error"
            )
    if user.confirmed:
        return {"message": "Your email is already confirmed"}
    await repository_users.confirmed_email(email, db)
    return {"message": "Email confirmed"}
    
    
@router.post('/request_email')
async def request_email(body: RequestEmail, background_tasks: BackgroundTasks, request: Request, db: DbSession):
    user = await repository_users.get_user_by_email(body.email, db)
    if user and not user.confirmed:
        background_tasks.add_task(send_email, EmailType.CONFIRM_EMAIL, user.email, user.first_name, user.last_name, str(request.base_url))
    
    return {
        "message": "If this email is registered and not yet confirmed, "
                   "a new confirmation link has been sent."
    }
    
@router.post('/forgot_password')
async def forgot_password(body: RequestEmail, background_tasks: BackgroundTasks, request: Request, db: DbSession):
    user = await repository_users.get_user_by_email(body.email, db)
    if user and user.confirmed:
        background_tasks.add_task(send_email, EmailType.RESET_PASSWORD, user.email, user.first_name, user.last_name, str(request.base_url))
        
    return {
        "message": "If this email is registered and confirmed, "
                   "a password reset email has been sent."
    }
    
@router.get('/reset_password/{token}', response_class=HTMLResponse, include_in_schema=False)
async def reset_rassword_form(token: str, request: Request):
    try:
        decode_token(token, PASSWORD_SCOPE)
    except TokenValidationError:
        return templates.TemplateResponse(
            request=request,
            name='reset_password_error.html',
            status_code=status.HTTP_400_BAD_REQUEST
        )
    return templates.TemplateResponse(
                request=request,
                name='reset_password.html',
                context={"token": token}
            )
    
@router.post('/reset_password', response_class=HTMLResponse, include_in_schema=False)
async def reset_password(
    request: Request,
    db: DbSession,
    token: Annotated[str, Form()],
    password: Annotated[str, Form()],
    confirm_password: Annotated[str, Form()]):
    
    try:
        email = decode_token(token, PASSWORD_SCOPE)['sub']
    except TokenValidationError:
        return templates.TemplateResponse(
        request=request,
        name='reset_password_error.html',
        status_code=status.HTTP_400_BAD_REQUEST,
    )
    user = await repository_users.get_user_by_email(email, db)
    if user is None:
        return templates.TemplateResponse(
            request=request,
            name='reset_password_error.html',
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    if len(confirm_password.strip()) > settings.MAX_PASSWORD_LEN or len(confirm_password.strip()) < settings.MIN_PASSWORD_LEN or password != confirm_password:
        return templates.TemplateResponse(
            request=request,
            name='reset_password.html',   
            context={'token': token, 'error': 'Passwords do not match.'},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
        
    hashed_password = hash_handler.get_password_hash(confirm_password)
    await repository_users.update_user(user, hashed_password, db)
    await invalidate_user_cache(email)
    
    return templates.TemplateResponse(
        request=request,
        name='reset_password_success.html'
    )