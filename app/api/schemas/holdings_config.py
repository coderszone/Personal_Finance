from __future__ import annotations
from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

# --- Shared ---
class PageBase(BaseModel):
    total: int
    limit: int
    offset: int

# --- Holdings Type ---
class HoldingsTypeBase(BaseModel):
    holdings_type_name: str
    holdings_type_desc: Optional[str] = None
    notes: Optional[str] = None

class HoldingsTypeCreate(HoldingsTypeBase):
    pass

class HoldingsTypeUpdate(BaseModel):
    holdings_type_name: Optional[str] = None
    holdings_type_desc: Optional[str] = None
    notes: Optional[str] = None

class HoldingsTypeOut(HoldingsTypeBase):
    holdings_type_config_id: int
    created_dttm: datetime
    last_updated_dttm: datetime
    model_config = ConfigDict(from_attributes=True)

class HoldingsTypePage(PageBase):
    rows: List[HoldingsTypeOut]

# --- Holdings Class ---
class HoldingsClassBase(BaseModel):
    holdings_class_name: str
    holdings_class_desc: Optional[str] = None
    notes: Optional[str] = None

class HoldingsClassCreate(HoldingsClassBase):
    pass

class HoldingsClassUpdate(BaseModel):
    holdings_class_name: Optional[str] = None
    holdings_class_desc: Optional[str] = None
    notes: Optional[str] = None

class HoldingsClassOut(HoldingsClassBase):
    holdings_class_config_id: int
    created_dttm: datetime
    last_updated_dttm: datetime
    model_config = ConfigDict(from_attributes=True)

class HoldingsClassPage(PageBase):
    rows: List[HoldingsClassOut]

# --- Holdings Events ---
class HoldingsEventBase(BaseModel):
    holdings_events_name: str
    holdings_event_desc: Optional[str] = None
    event_calc_type: Optional[str] = None
    default_sign: Optional[int] = None
    notes: Optional[str] = None

class HoldingsEventCreate(HoldingsEventBase):
    pass

class HoldingsEventUpdate(BaseModel):
    holdings_events_name: Optional[str] = None
    holdings_event_desc: Optional[str] = None
    event_calc_type: Optional[str] = None
    default_sign: Optional[int] = None
    notes: Optional[str] = None

class HoldingsEventOut(HoldingsEventBase):
    holdings_events_config_id: int
    created_dttm: datetime
    last_updated_dttm: datetime
    model_config = ConfigDict(from_attributes=True)

class HoldingsEventPage(PageBase):
    rows: List[HoldingsEventOut]

# --- Holdings Rules (Type-Class-Event) ---
class HoldingsRuleBase(BaseModel):
    holdings_tce_config_name: Optional[str] = None
    holdings_type_config_id: int
    holdings_class_config_id: int
    holdings_events_config_id: int
    event_calc_type: Optional[str] = None
    default_sign: Optional[int] = None
    is_active: str = "Y"
    notes: Optional[str] = None

class HoldingsRuleCreate(HoldingsRuleBase):
    pass

class HoldingsRuleUpdate(BaseModel):
    holdings_tce_config_name: Optional[str] = None
    holdings_type_config_id: Optional[int] = None
    holdings_class_config_id: Optional[int] = None
    holdings_events_config_id: Optional[int] = None
    event_calc_type: Optional[str] = None
    default_sign: Optional[int] = None
    is_active: Optional[str] = None
    notes: Optional[str] = None

class HoldingsRuleOut(HoldingsRuleBase):
    holdings_type_class_event_config_id: int
    created_dttm: datetime
    last_updated_dttm: datetime

    # Computed fields for UI display
    holdings_type_name: Optional[str] = None
    holdings_class_name: Optional[str] = None
    holdings_events_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class HoldingsRulePage(PageBase):
    rows: List[HoldingsRuleOut]
