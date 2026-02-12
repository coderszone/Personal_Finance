from __future__ import annotations

from datetime import date
from typing import Optional
from pydantic import BaseModel, Field


class TransactionTypeOverrideBase(BaseModel):
    account_name: str
    transaction_date: date
    description: str
    category: str
    subcategory: str
    role: Optional[str] = None
    sub_role: Optional[str] = None
    short_desc: Optional[str] = None
    notes: Optional[str] = None


class TransactionTypeOverrideCreate(TransactionTypeOverrideBase):
    pass


class TransactionTypeOverrideUpdate(BaseModel):
    account_name: Optional[str] = None
    transaction_date: Optional[date] = None
    description: Optional[str] = None
    category: Optional[str] = None
    subcategory: Optional[str] = None
    role: Optional[str] = None
    sub_role: Optional[str] = None
    short_desc: Optional[str] = None
    notes: Optional[str] = None


class TransactionTypeOverrideOut(TransactionTypeOverrideBase):
    acct_tdcrm_override_map_config_id: int

    class Config:
        from_attributes = True


class TransactionTypeOverridesPage(BaseModel):
    total: int
    limit: int
    offset: int
    rows: list[TransactionTypeOverrideOut]
