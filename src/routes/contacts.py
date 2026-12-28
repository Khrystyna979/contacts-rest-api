from fastapi import APIRouter, HTTPException, Depends, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated
from src.services.auth import get_current_user
from src.schemas.users import UserDb
from src.db.db import get_db
from src.schemas.contacts import ContactModel, ContactUpdate, ContactResponse
from src.repository import contacts as repository_contacts
from fastapi_limiter.depends import RateLimiter

router = APIRouter(prefix='/contacts', tags=["contacts"],
                   dependencies=[Depends(RateLimiter(times=30, seconds=60))])

CurrentUser = Annotated[UserDb, Depends(get_current_user)]
DbSession = Annotated[AsyncSession, Depends(get_db)]

@router.get('/', response_model=list[ContactResponse])  
async def read_contacts(user: CurrentUser,
                        skip: int = 0, 
                        limit: int = 10, 
                        first_name: str | None = Query(default=None), 
                        last_name: str | None = Query(default=None), 
                        email: str | None = Query(default=None), 
                        db: AsyncSession = Depends(get_db)):
    contacts = await repository_contacts.read_contacts(user, skip, limit, first_name, last_name, email, db)
    return contacts
    
@router.get('/birthdays', response_model=list[ContactResponse])
async def read_contacts_birthdays(user: CurrentUser, days: int = 7, db: AsyncSession = Depends(get_db)):
    contacts = await repository_contacts.read_contacts_birthdays(days, user, db)
    return contacts
    
    
@router.post('/', response_model=ContactResponse, status_code=status.HTTP_201_CREATED,
             dependencies=[Depends(RateLimiter(times=10, seconds=60))],
             description='No more than 10 requests per minute')
async def create_contact(body: ContactModel, user: CurrentUser, db: DbSession):
    contact_with_same_email = await repository_contacts.find_contact_by_email(body.email, user, db)
    if contact_with_same_email:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail='Contact with this email already exists'
        )
    contact = await repository_contacts.create_contact(body, user, db)
    return contact
    
@router.get('/{contact_id}', response_model=ContactResponse) 
async def read_contact(contact_id: int, user: CurrentUser, db: DbSession):
    contact = await repository_contacts.read_contact(contact_id, user, db)
    if contact:
        return contact
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contact not found')
    
    
@router.put('/{contact_id}', response_model=ContactResponse)
async def update_contact(contact_id: int, body: ContactUpdate, user: CurrentUser, db: DbSession):
    if body.email:
        contact_with_same_email = await repository_contacts.find_contact_by_email(body.email, user, db)
        if contact_with_same_email and contact_with_same_email.id != contact_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail='Contact with this email already exists'
            )
    updated_contact = await repository_contacts.update_contact(contact_id, body, user, db)
    if updated_contact:
        return updated_contact
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contact not found')
    
@router.delete('/{contact_id}', status_code=status.HTTP_204_NO_CONTENT)
async def delete_contact(contact_id: int, user: CurrentUser, db: DbSession):
    deleted_contact = await repository_contacts.delete_contact(contact_id, user, db)
    if deleted_contact is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail='Contact not found')
    return None