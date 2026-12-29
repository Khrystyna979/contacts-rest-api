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
    
def error_handler(request: Request, template_name: str, error_name: str | None = None, token: str | None = None):
    if token:
        return templates.TemplateResponse(
            request=request,
            name=template_name,   
            context={'token': token, 'error': error_name},
            status_code=status.HTTP_400_BAD_REQUEST,
        )
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        status_code=status.HTTP_400_BAD_REQUEST
    )
    
@router.get('/reset_password/{token}', response_class=HTMLResponse, include_in_schema=False)
async def reset_password_form(token: str, request: Request):
    try:
        decode_token(token, PASSWORD_SCOPE)
    except TokenValidationError:
        return error_handler(request, 'reset_password_error.html')
    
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
        return error_handler(request, 'reset_password_error.html')
    
    user = await repository_users.get_user_by_email(email, db)
    if user is None:
        return error_handler(request, 'reset_password_error.html')
    
    if len(confirm_password) > settings.MAX_PASSWORD_LEN:
        return error_handler(request, 'reset_password.html', error_name='Password is too long', token=token) 
    if len(confirm_password) < settings.MIN_PASSWORD_LEN:
        return error_handler(request, 'reset_password.html', error_name='Password is too short', token=token)
    if password != confirm_password:
        return error_handler(request, 'reset_password.html', error_name='Passwords do not match.', token=token)
        
    hashed_password = hash_handler.get_password_hash(confirm_password)
    await repository_users.update_password(user, hashed_password, db)
    await invalidate_user_cache(email)
    
    return templates.TemplateResponse(
        request=request,
        name='reset_password_success.html'
    )