from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, EmailStr


class UserModel(BaseModel):
    first_name: str = Field(min_length=1, max_length=50)
    last_name: str = Field(min_length=1, max_length=50)
    email: EmailStr = Field(max_length=50)
    password: str = Field(min_length=8, max_length=64)
    
class UserLogin(BaseModel):
    email: EmailStr = Field(max_length=50)
    password: str = Field(max_length=64)
      
class UserDb(BaseModel):
    id: int
    first_name: str
    last_name: str
    email: EmailStr
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
        
class UserResponse(BaseModel):
    user: UserDb
    detail: str = "User successfully created"
    
class TokenModel(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"