
from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class AccountBase(BaseModel):
    account_name: str = Field(..., max_length=255)
    bank_name: Optional[str] = Field(None, max_length=255)
    account_type: Optional[str] = Field(None, max_length=100)
    account_number: str = Field(..., max_length=255)
    open_date: Optional[date] = None
    active: Optional[str] = Field(None, max_length=20)
    location: Optional[str] = Field(None, max_length=255)
    currency: Optional[str] = Field(None, max_length=10)
    close_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=2000)


class AccountCreate(AccountBase):
    pass


class AccountUpdate(BaseModel):
    account_name: Optional[str] = Field(None, max_length=255)
    bank_name: Optional[str] = Field(None, max_length=255)
    account_type: Optional[str] = Field(None, max_length=100)
    account_number: Optional[str] = Field(None, max_length=255)
    open_date: Optional[date] = None
    active: Optional[str] = Field(None, max_length=20)
    location: Optional[str] = Field(None, max_length=255)
    currency: Optional[str] = Field(None, max_length=10)
    close_date: Optional[date] = None
    notes: Optional[str] = Field(None, max_length=2000)


class AccountOut(AccountBase):
    account_id: int
    created_dttm: datetime
    last_updated_dttm: datetime

    class Config:
        from_attributes = True


class AccountsListResponse(BaseModel):
    rows: List[AccountOut]
