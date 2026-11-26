from sqlalchemy.ext.asyncio import AsyncSession
from src.db.models import User
from src.schemas.users import UserModel
from sqlalchemy import select

async def get_user_by_email(email: str, db: AsyncSession) -> User:
    stmt = select(User).where(User.email==email)
    user = await db.scalar(stmt)
    return user

async def create_user(body: UserModel, hashed_password: str, db: AsyncSession) -> User:
    new_user = User(**body.model_dump(exclude={'password'}), password=hashed_password) 
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)
    return new_user

async def update_token(user: User, refresh_token: str | None, db: AsyncSession) -> None:
    user.refresh_token = refresh_token
    await db.commit()