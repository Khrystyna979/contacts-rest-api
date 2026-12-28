import asyncio
import logging
from typing import Annotated

import cloudinary
import cloudinary.exceptions
import cloudinary.uploader
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.db import get_db
from src.repository import users as repository_users
from src.schemas.users import UserDb
from src.services.auth import get_current_user, invalidate_user_cache

router = APIRouter(prefix='/users', tags=['users'])

CurrentUser = Annotated[UserDb, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]

logger = logging.getLogger(__name__)

ALLOWED_AVATAR_TYPES = {'image/jpeg', 'image/png', 'image/webp'}
MAX_AVATAR_SIZE = 5 * 1024 * 1024 


@router.get('/me/', response_model=UserDb)
async def read_users_me(current_user: CurrentUser):
    return current_user


@router.patch('/avatar', response_model=UserDb)
async def update_avatar_user(current_user: CurrentUser, db: DbSession, file: UploadFile = File()):
    if file.content_type not in ALLOWED_AVATAR_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail='Image format should be .jpeg, .png or .webp',
        )
    if file.size is not None and file.size > MAX_AVATAR_SIZE:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE, 
            detail='File is too large, max size is 5 MB')

    public_id = f'ContactsApp/avatars/{current_user.id}'
    try:
        result = await asyncio.to_thread(
            cloudinary.uploader.upload, file.file, public_id=public_id, overwrite=True
        )
    except cloudinary.exceptions.Error as exc:
        logger.exception('Cloudinary upload failed')
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail='Could not upload the image',
        ) from exc

    avatar_url = cloudinary.CloudinaryImage(public_id).build_url(
        width=250, height=250, crop='fill', version=result.get('version')
    )
    user = await repository_users.update_avatar(current_user.email, avatar_url, db)
    await invalidate_user_cache(user.email)
    return user