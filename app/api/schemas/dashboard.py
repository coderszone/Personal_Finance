from __future__ import annotations

from decimal import Decimal
from typing import List, Dict, Optional

from pydantic import BaseModel


class DashboardRow(BaseModel):
    category: str
    sub_category: Optional[str] = None
    # generic map: "YYYY-MM" -> amount
    monthly_values: Dict[str, Decimal]
    total: Decimal


class DashboardSection(BaseModel):
    title: str  # "Income" or "Expense"
    rows: List[DashboardRow]
    total: Decimal


class DashboardSummary(BaseModel):
    total_income: Decimal
    total_expense: Decimal
    net_income: Decimal


class DashboardResponse(BaseModel):
    sections: List[DashboardSection]
    summary: DashboardSummary
    # Start/End used for "columns" in UI
    all_months: List[str]
