from __future__ import annotations

from datetime import date, datetime

from typing import List, Optional

from pydantic import BaseModel, Field


class StagingLoadResponse(BaseModel):
    batch_id: int
    rows_read: int
    rows_inserted: int
    file_name: str
    account_name: Optional[str] = None
    format_id: Optional[str] = None


class StagingRowOut(BaseModel):
    transaction_staging_id: int
    batch_id: Optional[int] = None
    file_name: Optional[str] = None
    account_name: Optional[str] = None  # Changed from 'account' to match database column
    currency: Optional[str] = None
    transaction_date: Optional[date] = None
    credit_debit: Optional[str] = None
    description: Optional[str] = None
    transaction_amount: Optional[float] = None
    balance: Optional[float] = None
    processed_status: Optional[str] = None
    prediction_percentage: Optional[float] = None
    created_dttm: Optional[datetime] = None
    last_updated_dttm: Optional[datetime] = None

    class Config:
        from_attributes = True


class StagingRowsPage(BaseModel):
    total: int
    limit: int
    offset: int
    rows: List[StagingRowOut]


class StagingListResponse(BaseModel):
    rows: List[StagingRowOut]
    limit: int
    offset: int
    returned: int


class StagingPromoteRequest(BaseModel):
    batch_id: Optional[int] = None
    file_name: Optional[str] = None
    account_name: Optional[str] = None
    process_all: bool = False
    limit: int = Field(500, ge=1, le=5000)
    include_statuses: List[str] = Field(
        default_factory=lambda: ["PENDING", "MISSING", "MULTIPLE"],
        description="Statuses to pick up (case-insensitive)",
    )


class StagingPromoteResponse(BaseModel):
    picked: int = 0
    processed: int = 0
    duplicates: int = 0
    missing: int = 0
    multiple: int = 0
    errors: int = 0
