from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, EmailStr
from src.config.config import settings


class UserModel(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    email: EmailStr = Field(max_length=50)
    password: str = Field(min_length=settings.MIN_PASSWORD_LEN, max_length=settings.MAX_PASSWORD_LEN)
    
class UserLogin(BaseModel):
    email: EmailStr = Field(max_length=50)
    password: str = Field(max_length=settings.MAX_PASSWORD_LEN)
      
class UserDb(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: EmailStr
    created_at: datetime
    avatar: str | None = None

    model_config = ConfigDict(from_attributes=True)
        
class UserResponse(BaseModel):
    user: UserDb
    detail: str = "User successfully created"
    
class TokenModel(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    
class RequestEmail(BaseModel):
    email: EmailStr