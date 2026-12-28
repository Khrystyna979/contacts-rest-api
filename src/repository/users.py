import logging

from sqlalchemy.ext.asyncio import AsyncSession
from src.db.models import User
from src.schemas.users import UserModel
from sqlalchemy import select
from libgravatar import Gravatar

logger = logging.getLogger(__name__)

async def get_user_by_email(email: str, db: AsyncSession) -> User:
    stmt = select(User).where(User.email==email)
    user = await db.scalar(stmt)
    return user

async def create_user(body: UserModel, hashed_password: str, db: AsyncSession) -> User:
    avatar = None
    try:
        g = Gravatar(body.email)
        avatar = g.get_image()
    except Exception as e:
        logger.exception('Problem with avatar')
    new_user = User(**body.model_dump(exclude={'password'}), password=hashed_password, avatar=avatar) 
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user

async def update_token(user: User, refresh_token: str | None, db: AsyncSession) -> None:
    user.refresh_token = refresh_token
    await db.commit()
    
async def confirmed_email(email: str, db: AsyncSession) -> None:
    user = await get_user_by_email(email, db)
    user.confirmed = True
    await db.commit()
    
async def update_avatar(email: str, url: str, db: AsyncSession) -> User:
    user = await get_user_by_email(email, db)
    user.avatar = url
    await db.commit()
    await db.refresh(user)
    return user

async def update_password(user: User, new_password: str, db: AsyncSession):
    user.password = new_password
    user.refresh_token = None
    await db.commit()
    await db.refresh(user)