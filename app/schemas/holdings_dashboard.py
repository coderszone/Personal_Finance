from typing import List, Optional
from pydantic import BaseModel
from decimal import Decimal

class DashboardTile(BaseModel):
    holding_id: int
    name: str
    class_name: str
    type_name: str
    
    # Metrics
    market_value: Optional[Decimal] = None
    balance_update: Optional[Decimal] = None  # For BANK, EQUITY, RETIREMENT (same as market_value for these classes)
    current_liability: Optional[Decimal] = None
    net_value: Optional[Decimal] = None
    total_cash_out: Optional[Decimal] = None
    profit: Optional[Decimal] = None
    appreciation_pct: Optional[Decimal] = None
    yoy_growth_pct: Optional[Decimal] = None
    overall_growth_pct: Optional[Decimal] = None
    
    # Real Estate Specific
    buying_cost: Optional[Decimal] = None
    loan_amount: Optional[Decimal] = None
    down_payment: Optional[Decimal] = None
    avg_monthly_tax: Optional[Decimal] = None
    avg_monthly_maintenance: Optional[Decimal] = None
    income: Optional[Decimal] = None
    total_cash_net: Optional[Decimal] = None # Cash Out - Income
    months_owned: Optional[int] = None
    
    # Property Expenses (Real Estate)
    total_property_tax: Optional[Decimal] = None
    avg_monthly_property_tax: Optional[Decimal] = None
    
    total_maintenance: Optional[Decimal] = None
    avg_monthly_maintenance: Optional[Decimal] = None
    
    total_upgrades: Optional[Decimal] = None
    avg_monthly_upgrades: Optional[Decimal] = None
    
    total_asset_fee: Optional[Decimal] = None
    avg_monthly_asset_fee: Optional[Decimal] = None
    
    # Loan Aggregates (Real Estate)
    total_loan_amount: Optional[Decimal] = None
    total_principal_paid: Optional[Decimal] = None
    total_interest_paid: Optional[Decimal] = None
    total_loan_insurance: Optional[Decimal] = None
    total_fee_paid: Optional[Decimal] = None
    outstanding_balance: Optional[Decimal] = None
    
    # Metadata for UI logic
    has_linked_liabilities: bool = False
    is_standalone_liability: bool = False

    # Section Summary Fields
    is_section_summary: bool = False
    holdings_count: Optional[int] = None
    mom_growth_pct: Optional[Decimal] = None
    cumulative_growth_pct: Optional[Decimal] = None
    
    # Nested Holdings for Summary
    holdings_list: Optional[List['SectionHolding']] = None

class SectionHolding(BaseModel):
    holding_id: int
    name: str
    balance: Decimal
    allocation_pct: Decimal
    
class DashboardResponse(BaseModel):
    period: str  # YYYY-MM
    currency: str
    tiles: List[DashboardTile]

class MonthlyDetailRow(BaseModel):
    period: str # YYYY-MM
    
    market_value: Optional[Decimal] = None
    current_liability: Optional[Decimal] = None
    net_value: Optional[Decimal] = None
    total_cash_out: Optional[Decimal] = None
    profit: Optional[Decimal] = None
    appreciation_pct: Optional[Decimal] = None
    
    # Drilldown / Contributors (Simplified for now, can be expanded)
    # market_value_source: Optional[str] = None 
    # liability_breakdown: Optional[List[dict]] = None

class HoldingDetailsResponse(BaseModel):
    holding_id: int
    name: str
    currency: str
    history: List[MonthlyDetailRow]
