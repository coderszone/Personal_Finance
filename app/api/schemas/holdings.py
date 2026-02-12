from __future__ import annotations

from datetime import date, datetime
from typing import Optional
from decimal import Decimal

from pydantic import BaseModel, Field, ConfigDict


class HoldingBase(BaseModel):
    holdings_name: str
    description: Optional[str] = None
    start_date: Optional[date] = None
    location: Optional[str] = None
    fully_paid: Optional[str] = None
    expected_closure_date: Optional[date] = None
    actual_closure_date: Optional[date] = None
    is_active: Optional[str] = "Y"
    notes: Optional[str] = None
    
    # IDs for API creation/update
    holdings_type_config_id: Optional[int] = None
    holdings_class_config_id: Optional[int] = None
    account_id: Optional[int] = None
    holdings_associated_with: Optional[int] = None


class HoldingCreate(HoldingBase):
    pass


class HoldingUpdate(HoldingBase):
    pass


class HoldingOut(HoldingBase):
    holdings_id: int
    created_dttm: datetime
    last_updated_dttm: datetime

    # Display fields
    holdings_type_name: Optional[str] = None
    holdings_class_name: Optional[str] = None
    account_name: Optional[str] = None
    associated_with_holdings_name: Optional[str] = None
    
    model_config = ConfigDict(from_attributes=True)


class HoldingsPage(BaseModel):
    total: int
    limit: int
    offset: int
    rows: list[HoldingOut]


class UploadResult(BaseModel):
    rows_in_file: int
    inserted_count: int
    skipped_existing_count: int
    errors: list[dict] # {row_number: int, message: str}
