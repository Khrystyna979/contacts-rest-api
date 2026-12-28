from sqlalchemy.orm import mapped_column, Mapped, relationship
from sqlalchemy import Integer, String, Date, DateTime, func, ForeignKey, UniqueConstraint, Boolean
from src.db.db import Base
from datetime import date, datetime


class Contact(Base):
    __tablename__ = 'contacts'
    __table_args__ = (UniqueConstraint('email', 'user_id', name='unique_contact_user'),)
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    first_name: Mapped[str] = mapped_column(String(50), index=True)
    last_name: Mapped[str] = mapped_column(String(100), index=True)
    email: Mapped[str] = mapped_column(String(100), index=True)
    phone_number: Mapped[str] = mapped_column(String(20), index=True)
    birthday: Mapped[date] = mapped_column(Date)
    additional_info: Mapped[str | None] = mapped_column(String(200), default=None)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey('users.id', ondelete='CASCADE', name='fk_contacts_user_id_users'), index=True)
    user: Mapped['User'] = relationship(back_populates='contacts')
    
class User(Base):
    __tablename__ = 'users'
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    email: Mapped[str] = mapped_column(String(50), unique=True)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)    
    password: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    avatar: Mapped[str | None] = mapped_column(String(255))
    refresh_token: Mapped[str | None] = mapped_column(String(500), default=None)
    contacts: Mapped[list['Contact']] = relationship(back_populates='user', cascade='all, delete-orphan')