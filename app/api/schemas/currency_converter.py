from __future__ import annotations
from datetime import datetime, date
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel

class CurrencyConverterBase(BaseModel):
    rate_period: date
    from_currency: str
    to_currency: str
    conversion_factor: Decimal

class CurrencyConverterCreate(CurrencyConverterBase):
    pass

class CurrencyConverterUpdate(BaseModel):
    conversion_factor: Decimal

class CurrencyConverterOut(CurrencyConverterBase):
    exchange_rates_id: int
    created_dttm: datetime
    last_updated_dttm: datetime
    
    class Config:
        from_attributes = True

class CurrencyConverterPage(BaseModel):
    rows: List[CurrencyConverterOut]
    total: int
    limit: int
    offset: int
