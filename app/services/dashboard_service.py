from typing import List, Dict, Any, Optional
from datetime import datetime
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import select, and_, func, case
from dateutil.relativedelta import relativedelta

from app.models import (
    HoldingsEvent,
    Holding,
    HoldingsClassConfig,
    HoldingsEventsConfig,
    HoldingsTypeConfig,
    HoldingsTypeClassEventConfig,
    ExchangeRate,
    TransactionEntry,
    Account
)

def get_net_worth_data(
    db: Session,
    from_period: str, # YYYY-MM
    to_period: str,   # YYYY-MM
    currency: str = "USD"
) -> Dict[str, Any]:
    """
    Calculates Net Worth snapshot for the given period range.
    """
    
    # 1. Parse Periods
    # 1. Parse Periods
    if from_period == 'ALL':
        # Find earliest event date
        min_date = db.query(func.min(HoldingsEvent.event_date)).scalar()
        if min_date:
            start_date = min_date.replace(day=1)
        else:
            start_date = datetime.now().date().replace(day=1) # Fallback
    else:
        try:
            start_date = datetime.strptime(from_period, "%Y-%m").date().replace(day=1)
        except ValueError:
            raise ValueError("Invalid date format. Use YYYY-MM or 'ALL'.")

    try:
        end_date = datetime.strptime(to_period, "%Y-%m").date().replace(day=1) + relativedelta(months=1, days=-1) # End of month
    except ValueError:
        raise ValueError("Invalid date format. Use YYYY-MM.")

    # Generate list of month keys for the response (inclusive)
    periods = []
    curr = start_date
    while curr <= end_date:
        periods.append(curr.strftime("%Y-%m"))
        curr += relativedelta(months=1)

    # 2. Define Rules (Dynamic)
    # Query active "SNAPSHOT" rules from DB
    rule_stmt = (
        select(
            HoldingsTypeConfig.holdings_type_name,
            HoldingsClassConfig.holdings_class_name,
            HoldingsEventsConfig.holdings_events_name,
            func.coalesce(HoldingsTypeClassEventConfig.event_calc_type, HoldingsEventsConfig.event_calc_type).label('calc_type')
        )
        .join(HoldingsTypeConfig, HoldingsTypeClassEventConfig.holdings_type_config_id == HoldingsTypeConfig.holdings_type_config_id)
        .join(HoldingsClassConfig, HoldingsTypeClassEventConfig.holdings_class_config_id == HoldingsClassConfig.holdings_class_config_id)
        .join(HoldingsEventsConfig, HoldingsTypeClassEventConfig.holdings_events_config_id == HoldingsEventsConfig.holdings_events_config_id)
        .where(
            HoldingsTypeClassEventConfig.is_active == 'Y'
        )
    )
    
    db_rules = db.execute(rule_stmt).all()
    
    asset_rules = {}
    liability_rules = {}
    
    for row in db_rules:
        t_name, c_name, e_name, c_type = row
        # Only care about SNAPSHOT types for Net Worth
        if c_type != 'SNAPSHOT':
            continue
            
        if t_name == 'ASSET':
            if c_name not in asset_rules: asset_rules[c_name] = []
            asset_rules[c_name].append(e_name)
        elif t_name == 'LIABILITY':
            if c_name not in liability_rules: liability_rules[c_name] = []
            liability_rules[c_name].append(e_name)

    # Flatten for query filter
    valid_classes = list(asset_rules.keys()) + list(liability_rules.keys())
    
    # 3. Fetch Data
    # We need to query per month because "latest in month" is tricky to do in one SQL query for multiple months efficiently 
    # without window functions or complex group bys. 
    # Given the scale (personal finance), iterating months is safer and clearer.
    
    snapshot_assets = []
    snapshot_liabilities = []
    snapshot_totals = {} # Map period -> {assets: 0, liabilities: 0}

    for p_str in periods:
        p_date = datetime.strptime(p_str, "%Y-%m").date()
        p_start = p_date.replace(day=1)
        p_end = p_start + relativedelta(months=1, days=-1)
        
        # Initialize totals
        snapshot_totals[p_str] = {"total_assets": 0.0, "total_liabilities": 0.0, "net_worth": 0.0}

        # Query for this specific month
        # We need: Holding Info, Event Value, converted if necessary.
        # Logic: Get latest event for each holding within [p_start, p_end]
        # Filter: Class in valid_classes AND Event in Rule for that Class.
        
        stmt = (
            select(
                HoldingsEvent,
                Holding.holdings_name,
                # Holding.holdings_currency,  <-- Removed
                HoldingsClassConfig.holdings_class_name,
                HoldingsEventsConfig.holdings_events_name
            )
            .join(Holding, HoldingsEvent.holdings_id == Holding.holdings_id)
            .join(HoldingsClassConfig, Holding.holdings_class_config_id == HoldingsClassConfig.holdings_class_config_id)
            .join(HoldingsEventsConfig, HoldingsEvent.holdings_events_config_id == HoldingsEventsConfig.holdings_events_config_id)
            .where(
                HoldingsEvent.event_date >= p_start,
                HoldingsEvent.event_date <= p_end,
                HoldingsEvent.status == 'ACTIVE',
                HoldingsClassConfig.holdings_class_name.in_(valid_classes)
            )
            .order_by(
                HoldingsEvent.holdings_id,
                HoldingsEvent.event_date.desc(),
                HoldingsEvent.holdings_events_id.desc() # Tie breaker
            )
        )
        
        rows = db.execute(stmt).all()
        
        # Deduplicate: Keep only first (latest) per holding
        seen_holdings = set()
        
        month_assets = 0.0
        month_liabilities = 0.0
        
        for row in rows:
            ev, h_name, c_name, e_name = row # Unpack 4 items now
            
            if ev.holdings_id in seen_holdings:
                continue
            
            # Check if event matches specific rule for class
            is_asset = c_name in asset_rules and e_name in asset_rules[c_name]
            is_liability = c_name in liability_rules and e_name in liability_rules[c_name]
            
            if not (is_asset or is_liability):
                continue

            seen_holdings.add(ev.holdings_id)
            
            # Value Calculation
            val = 0.0
            if currency == "USD":
                val = float(ev.amount_usd) if ev.amount_usd is not None else 0.0
            elif currency == "INR":
                val = float(ev.amount_inr) if ev.amount_inr is not None else 0.0
            
            # Add to list
            item = {
                "period": p_str,
                "holding_name": h_name,
                "holding_class": c_name,
                "value": val
            }
            
            if is_asset:
                snapshot_assets.append(item)
                month_assets += val
            else:
                snapshot_liabilities.append(item)
                month_liabilities += val
        
        # Update Totals
        snapshot_totals[p_str]["total_assets"] = month_assets
        snapshot_totals[p_str]["total_liabilities"] = month_liabilities
        snapshot_totals[p_str]["net_worth"] = month_assets - month_liabilities

    # 4. Format Totals for Response
    formatted_totals = []
    for p_str in periods:
        t = snapshot_totals[p_str]
        formatted_totals.append({
            "period": p_str,
            "total_assets": t["total_assets"],
            "total_liabilities": t["total_liabilities"],
            "net_worth": t["net_worth"]
        })
        
    return {
        "currency": currency,
        "periods": periods,
        "assets": snapshot_assets,
        "liabilities": snapshot_liabilities,
        "totals": formatted_totals
    }


def get_transaction_dashboard_summary(
    db: Session,
    start_date: str, # YYYY-MM-DD
    end_date: str,   # YYYY-MM-DD
    currency_mode: str = "USD",
    account_names: Optional[List[str]] = None,
    sort_order: str = "desc"
) -> Dict[str, Any]:
    """
    Aggregates transaction data for the dashboard.
    """
    # 1. Base Query
    # We will aggregate by month (derived from transaction_date)
    # SQLite/Postgres syntax for month extraction varies, but since we are strictly filtering by date range,
    # we can fetch granular data or group by formatted date string if DB supports it.
    # For portability, let's fetch individual rows or group by simple year/month extraction if possible.
    # Given the likely volume, grouping in DB is better.
    
    # However, to be safe with cross-DB SQL (sqlite vs postgres), let's try to do basic filtering in SQL and aggregation can be done in Pandas if volume is low (<10k rows), or use simple extract.
    # Let's use Pandas for flexibility as this is a personal finance app (low data volume).
    
    q = select(
        TransactionEntry.transaction_date,
        TransactionEntry.category,
        TransactionEntry.sub_category,
        TransactionEntry.transaction_amount,
        TransactionEntry.usd_amount,
        TransactionEntry.inr_amount,
        TransactionEntry.role  # Added role
    ).where(
        TransactionEntry.transaction_date >= datetime.strptime(start_date, "%Y-%m-%d").date(),
        TransactionEntry.transaction_date <= datetime.strptime(end_date, "%Y-%m-%d").date(),
        TransactionEntry.processed_status != 'Exclude'
    )

    if account_names:
        q = q.join(Account, TransactionEntry.account_id == Account.account_id).where(
            Account.account_name.in_(account_names)
        )

    rows = db.execute(q).all()

    if not rows:
        return {
            "sections": [],
            "summary": {"total_income": 0, "total_expense": 0, "net_income": 0},
            "all_months": []
        }

    # 2. Process with Pandas
    data = []
    for r in rows:
        t_date, cat, sub_cat, amt, usd, inr, role = r
        val = 0.0
        if currency_mode == "USD":
            val = float(usd) if usd is not None else (float(amt) if amt is not None else 0.0)
        else:
            val = float(inr) if inr is not None else (float(amt) if amt is not None else 0.0)
            
        data.append({
            "date": t_date,
            "month": t_date.strftime("%Y-%m"),
            "category": cat or "Uncategorized",
            "sub_category": sub_cat,
            "role": role,
            "amount": val
        })

    df = pd.DataFrame(data)
    
    # 3. Aggregates
    
    # Generate all months in range
    all_months = sorted(list(set(d["month"] for d in data)))
    
    # Define Sections
    # 1. Income (role=INCOME)
    # 2. Expense (role=EXPENSE, LIABILITY)
    # 3. Transfer to Indian Account (role=TRANSFER_IND)
    # 4. Transfer To Shilpa Account (role=TRANSFER_SHILPA)
    # 5. Transfer to Internal Account (role=TRANSFER_SAV, TRANSFER_ACCT)

    def get_section_key(role):
        r = (role or '').upper()
        if r == 'INCOME': return 'Income'
        if r in ('EXPENSE', 'LIABILITY'): return 'Expenses'
        if r == 'TRANSFER_IND': return 'Transfer to Indian Account'
        if r == 'TRANSFER_SHILPA': return 'Transfer To Shilpa Account'
        if r in ('TRANSFER_SAV', 'TRANSFER_ACCT'): return 'Transfer to Internal Account'
        return 'Other'

    df['section'] = df['role'].apply(get_section_key)

    # Calculate Totals for Summary (Income/Expense only)
    income_df = df[df['section'] == 'Income']
    expense_df = df[df['section'] == 'Expenses']
    
    total_income = income_df['amount'].sum()
    total_expense = expense_df['amount'].sum()
    net_income = total_income + total_expense # Expense is negative

    # Grouping
    # Group by Section, Category, SubCategory, Month
    grouped = df.groupby(['section', 'category', 'sub_category', 'month'])['amount'].sum().reset_index()
    
    # Construct Output Sections
    # We want 5 specific sections in order
    target_sections = [
        'Income',
        'Expenses',
        'Transfer to Indian Account',
        'Transfer To Shilpa Account',
        'Transfer to Internal Account'
    ]
    
    final_sections = []
    
    for section_name in target_sections:
        section_df = grouped[grouped['section'] == section_name]
        
        # Aggregate logic per section
        # We need a list of rows { category, sub_category, monthly_values: {}, total: X }
        
        # Sub-group by cat/subcat to get rows
        # We can iterate unique (cat, sub) pairs in this section
        
        row_map = {} # (cat, sub) -> { total, monthly }
        
        for _, row in section_df.iterrows():
            key = (row['category'], row['sub_category'])
            if key not in row_map:
                row_map[key] = {'total': 0.0, 'monthly': {}}
            
            row_map[key]['monthly'][row['month']] = row['amount']
            row_map[key]['total'] += row['amount']
            
        # Convert map to list
        section_rows = []
        section_total = 0.0
        
        for (cat, sub), info in row_map.items():
            section_rows.append({
                "category": cat,
                "sub_category": sub,
                "monthly_values": info['monthly'],
                "total": info['total']
            })
            section_total += info['total']
            
        # Sort rows
        # Income: Descending
        # Expense: Ascending (most negative first) or Magnitude Descending?
        # Let's do Magnitude Descending for all
        section_rows.sort(key=lambda x: abs(x['total']), reverse=True)
        
        final_sections.append({
            "title": section_name,
            "rows": section_rows,
            "total": section_total
        })

    return {
        "sections": final_sections,
        "summary": {
            "total_income": total_income,
            "total_expense": total_expense,
            "net_income": net_income
        },
        "all_months": all_months
    }
