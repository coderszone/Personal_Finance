from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class TransactionEntryBase(BaseModel):
    # Admin UI uses account_name, but backend stores account_name in table.
    # Some endpoints may still accept account_id for compatibility.
    account_id: Optional[int] = Field(default=None, description="Account id (optional if account_name provided)")
    account_name: Optional[str] = Field(default=None, description="Account name (preferred)")

    currency: Optional[str] = None
    transaction_date: Optional[date] = None
    transaction_amount: Optional[Decimal] = None
    usd_amount: Optional[Decimal] = None
    inr_amount: Optional[Decimal] = None
    category: Optional[str] = None
    sub_category: Optional[str] = None
    role: Optional[str] = None
    sub_role: Optional[str] = None
    description: Optional[str] = None
    short_description: Optional[str] = None
    segment: Optional[str] = None
    notes: Optional[str] = None
    processed_status: Optional[str] = None


class TransactionEntryCreate(TransactionEntryBase):
    # require at least one of account_id/account_name
    pass


class TransactionEntryUpdate(TransactionEntryBase):
    pass


class TransactionEntryOut(BaseModel):
    transaction_id: int
    account_id: Optional[int] = None
    account_name: str

    currency: Optional[str] = None
    transaction_date: Optional[date] = None
    transaction_amount: Optional[Decimal] = None
    usd_amount: Optional[Decimal] = None
    inr_amount: Optional[Decimal] = None
    category: Optional[str] = None
    sub_category: Optional[str] = None
    role: Optional[str] = None
    sub_role: Optional[str] = None
    description: Optional[str] = None
    short_description: Optional[str] = None
    segment: Optional[str] = None
    notes: Optional[str] = None
    processed_status: Optional[str] = None
    created_dttm: Optional[datetime] = None
    last_updated_dttm: Optional[datetime] = None

    class Config:
        from_attributes = True


class TransactionEntriesPage(BaseModel):
    """Paged response wrapper used by the UI for server-side filtering."""
    rows: List[TransactionEntryOut]
    total: int
    limit: int
    offset: int
