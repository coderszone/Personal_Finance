from datetime import datetime, date
from decimal import Decimal
from typing import Optional, Tuple

from sqlalchemy import select, and_, extract, func, update, delete, or_
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models import (
    HoldingsEventsStaging,
    HoldingsEvent,
    Holding,
    HoldingsEventsConfig,
    HoldingsTypeClassEventConfig,
    ExchangeRate,
    HoldingsEventsStagingArchive,
    HoldingsTypeConfig, 
    HoldingsClassConfig 
)

def promote_staging_data(db: Session) -> dict:
    rows = db.scalars(select(HoldingsEventsStaging)).all()
    stats = {
        "total": len(rows),
        "promoted": 0,
        "inserted": 0,
        "updated": 0,
        "errored": 0,
        "archived": 0
    }

    for row in rows:
        # Start a nested transaction for this row to isolate failures
        # In SQLAlchemy with a global session, we usually use savepoints or just simple commit/rollback if we don't mind main transaction being split.
        # But 'db' passed here is usually one session.
        # Pattern: Try logic -> commit. If fails -> rollback -> set error -> commit.
        
        try:
            _process_single_row(db, row, stats)
            db.commit()
            stats["promoted"] += 1
            stats["archived"] += 1
        except ValueError as ve:
            db.rollback()
            row.status = 'ERROR'
            row.notes = str(ve)
            db.add(row) # Re-add to session
            try:
                db.commit()
            except:
                db.rollback()
            stats["errored"] += 1
        except Exception as e:
            db.rollback()
            row.status = 'ERROR'
            row.notes = f"System Error: {str(e)}"
            db.add(row)
            try:
                db.commit()
            except:
                db.rollback()
            stats["errored"] += 1
            
    return stats

def _process_single_row(db: Session, row: HoldingsEventsStaging, stats: dict):
    # 1. Resolve Holdings ID
    if not row.holdings_name:
        raise ValueError("Missing holdings_name")
    
    holding = db.scalar(select(Holding).where(Holding.holdings_name == row.holdings_name))
    if not holding:
        raise ValueError(f"Holding '{row.holdings_name}' not found")
        
    # 2. Resolve Event Config ID
    if not row.holdings_events_name:
        raise ValueError("Missing holdings_events_name")
        
    event_config = db.scalar(select(HoldingsEventsConfig).where(HoldingsEventsConfig.holdings_events_name == row.holdings_events_name))
    if not event_config:
        raise ValueError(f"Event Event '{row.holdings_events_name}' not found")
        
    # 3. Resolve Type-Class-Event Config
    # From holding -> type_id, class_id
    # From event_config -> events_config_id
    tce_config = db.scalar(
        select(HoldingsTypeClassEventConfig).where(
            and_(
                HoldingsTypeClassEventConfig.holdings_type_config_id == holding.holdings_type_config_id,
                HoldingsTypeClassEventConfig.holdings_class_config_id == holding.holdings_class_config_id,
                HoldingsTypeClassEventConfig.holdings_events_config_id == event_config.holdings_events_config_id,
                HoldingsTypeClassEventConfig.is_active == 'Y'
            )
        )
    )
    if not tce_config:
        # Try to get type/class names for better error message
        t_name = db.scalar(select(HoldingsTypeConfig.holdings_type_name).where(HoldingsTypeConfig.holdings_type_config_id == holding.holdings_type_config_id))
        c_name = db.scalar(select(HoldingsClassConfig.holdings_class_name).where(HoldingsClassConfig.holdings_class_config_id == holding.holdings_class_config_id))
        raise ValueError(f"Mapping not valid/active for Type='{t_name}', Class='{c_name}', Event='{row.holdings_events_name}'")

    # 4. FX Conversion
    input_amt = row.input_amount or Decimal(0)
    input_curr = (row.input_currency or "").upper()
    
    if not input_curr:
        raise ValueError("Missing input_currency")
        
    amount_usd = None
    amount_inr = None
    
    if input_curr == 'USD':
        amount_usd = input_amt
        # Convert to INR
        rate = _get_conversion_rate(db, 'USD', 'INR', row.event_date)
        if rate is None:
            raise ValueError(f"Missing FX Rate USD->INR for {row.event_date.strftime('%Y-%m')}")
        amount_inr = input_amt * rate
        
    elif input_curr == 'INR':
        amount_inr = input_amt
        # Convert to USD
        rate = _get_conversion_rate(db, 'INR', 'USD', row.event_date)
        if rate is None:
            raise ValueError(f"Missing FX Rate INR->USD for {row.event_date.strftime('%Y-%m')}")
        amount_usd = input_amt * rate
        
    else:
        # Convert to USD
        rate_usd = _get_conversion_rate(db, input_curr, 'USD', row.event_date)
        if rate_usd is None:
            raise ValueError(f"Missing FX Rate {input_curr}->USD for {row.event_date.strftime('%Y-%m')}")
        amount_usd = input_amt * rate_usd
        
        # Convert to INR
        rate_inr = _get_conversion_rate(db, input_curr, 'INR', row.event_date)
        if rate_inr is None:
            raise ValueError(f"Missing FX Rate {input_curr}->INR for {row.event_date.strftime('%Y-%m')}")
        amount_inr = input_amt * rate_inr

    # 5. Upsert into HoldingsEvents
    # Uniqueness: event_date, holdings_id, holdings_type_class_event_config_id
    existing_event = db.scalar(
        select(HoldingsEvent).where(
            and_(
                HoldingsEvent.event_date == row.event_date,
                HoldingsEvent.holdings_id == holding.holdings_id,
                HoldingsEvent.holdings_type_class_event_config_id == tce_config.holdings_type_class_event_config_id
            )
        )
    )
    
    if existing_event:
        # Update
        existing_event.input_currency = input_curr
        existing_event.input_amount = input_amt
        existing_event.amount_usd = amount_usd
        existing_event.amount_inr = amount_inr
        existing_event.description = row.description
        existing_event.status = 'PROMOTED' # or 'ACTIVE'? Staging says status='PENDING' usually. Target table status? Let's use 'ACTIVE' or just copy staging if meant to be final. 
        # User prompt: "status... UPDATE it with staging values".
        # Staging status for a valid row is usually PENDING. We probably want 'ACTIVE' in the final table?
        # Or does the user put 'FINAL' in staging?
        # Requirement: "If a row exists: UPDATE it with staging values (... status ...)."
        # But if staging status is PENDING, do we want PENDING in master?
        # Usually Master status is 'Active' or 'Verified'. 
        # However, following instructions strictly: update with staging values.
        # BUT, wait. If Promote succeeds, the status implies it is now live.
        # If I copy 'PENDING' to master, it looks pending.
        # Let's assume for now we explicitly set it to 'ACTIVE' unless staging has a specific business status column that isn't the workflow status.
        # Looking at Staging model: `status: Mapped[Optional[str]]`.
        # Taking a guess: logic usually sets this to 'ACTIVE' upon promotion unless overridden. 
        # But if the prompt says "update... with staging values", and staging has 'PENDING', that might be weird.
        # Let's look at `notes`. 
        # Actually, "status" in `HoldingsEvent` might mean something different than "row processing status".
        # Let's set it to 'ACTIVE' for the promoted record, or use input if meaningful.
        # I'll use simple logic: If staging status is 'PENDING' 'ERROR' 'PROMOTED', ignore it and set 'ACTIVE'. 
        # If it's something else (business status), keep it.
        # Actually, safest is to default to 'ACTIVE' if staging is PENDING/PROMOTED.
        
        target_status = row.status
        if target_status in ('PENDING', 'ERROR', 'PROMOTED', None):
            target_status = 'ACTIVE'
            
        existing_event.status = target_status
        existing_event.notes = row.notes
        existing_event.holdings_events_config_id = event_config.holdings_events_config_id # Just to be safe
        existing_event.last_updated_dttm = datetime.utcnow()
        stats["updated"] += 1
    else:
        # Insert
        target_status = row.status
        if target_status in ('PENDING', 'ERROR', 'PROMOTED', None):
            target_status = 'ACTIVE'
            
        new_event = HoldingsEvent(
            holdings_id=holding.holdings_id,
            event_date=row.event_date,
            description=row.description,
            holdings_type_class_event_config_id=tce_config.holdings_type_class_event_config_id,
            holdings_events_config_id=event_config.holdings_events_config_id,
            input_currency=input_curr,
            input_amount=input_amt,
            amount_usd=amount_usd,
            amount_inr=amount_inr,
            status=target_status,
            notes=row.notes
        )
        db.add(new_event)
        stats["inserted"] += 1

    # 6. Archive
    archive_row = HoldingsEventsStagingArchive(
        event_date=row.event_date,
        holdings_name=row.holdings_name,
        holdings_events_name=row.holdings_events_name,
        input_currency=row.input_currency,
        input_amount=row.input_amount,
        description=row.description,
        status='PROMOTED',
        notes=row.notes,
        created_dttm=row.created_dttm
    )
    db.add(archive_row)
    db.delete(row)

def _get_conversion_rate(db: Session, from_c: str, to_c: str, date_val: date) -> Optional[Decimal]:
    if from_c == to_c:
        return Decimal(1)
        
    stmt = select(func.max(ExchangeRate.conversion_factor)).where(
        and_(
            extract('year', ExchangeRate.rate_period) == date_val.year,
            extract('month', ExchangeRate.rate_period) == date_val.month,
            ExchangeRate.from_currency == from_c,
            ExchangeRate.to_currency == to_c
        )
    )
    return db.scalar(stmt)
