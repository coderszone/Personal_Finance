from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class TransactionTypeBase(BaseModel):
    account_name: str = Field(..., description="User-friendly account identifier (unique)")
    description: str
    category: str
    subcategory: str
    role: Optional[str] = None
    sub_role: Optional[str] = None
    short_description: str


class TransactionTypeCreate(TransactionTypeBase):
    pass


class TransactionTypeUpdate(BaseModel):
    # account_name is not editable by default; keep optional if you want to move ownership
    account_name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    role: Optional[str] = None
    sub_role: Optional[str] = None
    short_description: Optional[str] = None


class TransactionTypeOut(TransactionTypeBase):
    transaction_type_id: int

    class Config:
        from_attributes = True


class TransactionTypesPage(BaseModel):
    total: int
    limit: int
    offset: int
    rows: list[TransactionTypeOut]
