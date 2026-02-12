from datetime import date, datetime
from typing import Optional, List
from decimal import Decimal
from pydantic import BaseModel, Field

class HoldingStagingBase(BaseModel):
    event_date: Optional[date] = None
    holdings_name: Optional[str] = None
    holdings_events_name: Optional[str] = None
    input_currency: Optional[str] = None
    input_amount: Optional[Decimal] = None
    description: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None

class HoldingStagingOut(HoldingStagingBase):
    holdings_events_staging_id: int
    created_dttm: datetime
    
    class Config:
        from_attributes = True

class StagingPage(BaseModel):
    rows: List[HoldingStagingOut]
    total: int
    limit: int
    offset: int

class UploadResult(BaseModel):
    inserted_count: int
    error_count: int
    errors: List[str] = [] # Limit to top 10 messages

class FilterOptions(BaseModel):
    holdings_names: List[str]
    statuses: List[str]
    currencies: List[str]
