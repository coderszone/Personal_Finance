from typing import Optional, List
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, HTTPException, Body
from sqlalchemy.orm import Session
from sqlalchemy import select, func, or_, delete, and_, text

from app.api.deps import get_db
from app.models import (
    HoldingsEvent, 
    Holding, 
    HoldingsEventsConfig, 
    HoldingsTypeConfig, 
    HoldingsClassConfig,
    HoldingsTypeClassEventConfig
)
from pydantic import BaseModel

router = APIRouter(prefix="/holdings-events", tags=["Holdings Events"])

# Schemas
class HoldingsEventOut(BaseModel):
    holdings_events_id: int
    holdings_id: int
    holdings_name: str
    holdings_type_name: Optional[str]
    holdings_class_name: Optional[str]
    event_name: Optional[str]
    
    event_date: Optional[date]
    input_currency: Optional[str]
    input_amount: Optional[Decimal]
    amount_usd: Optional[Decimal]
    amount_inr: Optional[Decimal]
    
    description: Optional[str]
    status: Optional[str]
    notes: Optional[str]
    created_dttm: datetime

    class Config:
        from_attributes = True

class HoldingsEventPage(BaseModel):
    rows: List[HoldingsEventOut]
    total: int
    limit: int
    offset: int

class HoldingsEventUpdate(BaseModel):
    description: Optional[str] = None
    input_currency: Optional[str] = None
    input_amount: Optional[Decimal] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    # event_date? User req said "event_date if allowed". Let's allow it.
    event_date: Optional[date] = None

class HEFilterOptions(BaseModel):
    holdings_names: List[str]
    event_names: List[str]
    types: List[str]
    classes: List[str]
    statuses: List[str]
    currencies: List[str]


@router.get("", response_model=HoldingsEventPage)
def list_holdings_events(
    db: Session = Depends(get_db),
    holdings_name: Optional[str] = Query(None),
    event_name: Optional[str] = Query(None),
    holdings_type: Optional[str] = Query(None),
    holdings_class: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    currency: Optional[str] = Query(None),
    date_from: Optional[date] = Query(None),
    date_to: Optional[date] = Query(None),
    q: Optional[str] = Query(None),
    limit: int = 100,
    offset: int = 0,
    sort_by: Optional[str] = None,
    sort_dir: str = 'desc'
):
    stmt = select(
        HoldingsEvent,
        Holding.holdings_name,
        HoldingsEventsConfig.holdings_events_name,
        HoldingsTypeConfig.holdings_type_name,
        HoldingsClassConfig.holdings_class_name
    ).join(
        Holding, HoldingsEvent.holdings_id == Holding.holdings_id
    ).join(
        HoldingsEventsConfig, HoldingsEvent.holdings_events_config_id == HoldingsEventsConfig.holdings_events_config_id
    ).join(
        HoldingsTypeConfig, Holding.holdings_type_config_id == HoldingsTypeConfig.holdings_type_config_id, isouter=True
    ).join(
        HoldingsClassConfig, Holding.holdings_class_config_id == HoldingsClassConfig.holdings_class_config_id, isouter=True
    )

    if holdings_name:
        stmt = stmt.where(Holding.holdings_name == holdings_name)
    if event_name:
        stmt = stmt.where(HoldingsEventsConfig.holdings_events_name == event_name)
    if holdings_type:
        stmt = stmt.where(HoldingsTypeConfig.holdings_type_name == holdings_type)
    if holdings_class:
        stmt = stmt.where(HoldingsClassConfig.holdings_class_name == holdings_class)
    if status:
        stmt = stmt.where(HoldingsEvent.status == status)
    if currency:
        stmt = stmt.where(HoldingsEvent.input_currency == currency)
    if date_from:
        stmt = stmt.where(HoldingsEvent.event_date >= date_from)
    if date_to:
        stmt = stmt.where(HoldingsEvent.event_date <= date_to)

    if q:
        search = f"%{q.strip().upper()}%"
        stmt = stmt.where(or_(
            func.upper(Holding.holdings_name).like(search),
            func.upper(HoldingsEventsConfig.holdings_events_name).like(search),
            func.upper(HoldingsEvent.description).like(search),
            func.upper(HoldingsEvent.notes).like(search)
        ))

    # Count
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = db.scalar(count_stmt)

    # Sort
    # Mapping sort keys to columns
    sort_col = HoldingsEvent.created_dttm
    if sort_by == 'event_date': sort_col = HoldingsEvent.event_date
    elif sort_by == 'holdings_name': sort_col = Holding.holdings_name
    elif sort_by == 'event_name': sort_col = HoldingsEventsConfig.holdings_events_name
    elif sort_by == 'input_amount': sort_col = HoldingsEvent.input_amount
    elif sort_by == 'status': sort_col = HoldingsEvent.status
    
    if sort_dir == 'asc':
        stmt = stmt.order_by(sort_col.asc())
    else:
        stmt = stmt.order_by(sort_col.desc())

    stmt = stmt.limit(limit).offset(offset)
    
    results = db.execute(stmt).all()
    
    # Transform to schema
    rows = []
    for r in results:
        (evt, h_name, e_name, t_name, c_name) = r
        row = HoldingsEventOut(
            holdings_events_id=evt.holdings_events_id,
            holdings_id=evt.holdings_id,
            holdings_name=h_name,
            holdings_type_name=t_name,
            holdings_class_name=c_name,
            event_name=e_name,
            event_date=evt.event_date,
            input_currency=evt.input_currency,
            input_amount=evt.input_amount,
            amount_usd=evt.amount_usd,
            amount_inr=evt.amount_inr,
            description=evt.description,
            status=evt.status,
            notes=evt.notes,
            created_dttm=evt.created_dttm
        )
        rows.append(row)

    return HoldingsEventPage(rows=rows, total=total or 0, limit=limit, offset=offset)

@router.get("/filters", response_model=HEFilterOptions)
def get_filters(db: Session = Depends(get_db)):
    h_names = db.scalars(select(Holding.holdings_name).distinct().order_by(Holding.holdings_name)).all()
    e_names = db.scalars(select(HoldingsEventsConfig.holdings_events_name).distinct().order_by(HoldingsEventsConfig.holdings_events_name)).all()
    types = db.scalars(select(HoldingsTypeConfig.holdings_type_name).distinct().order_by(HoldingsTypeConfig.holdings_type_name)).all()
    classes = db.scalars(select(HoldingsClassConfig.holdings_class_name).distinct().order_by(HoldingsClassConfig.holdings_class_name)).all()
    statuses = db.scalars(select(HoldingsEvent.status).distinct().order_by(HoldingsEvent.status)).all()
    currencies = db.scalars(select(HoldingsEvent.input_currency).distinct().order_by(HoldingsEvent.input_currency)).all()
    
    return HEFilterOptions(
        holdings_names=[x for x in h_names if x],
        event_names=[x for x in e_names if x],
        types=[x for x in types if x],
        classes=[x for x in classes if x],
        statuses=[x for x in statuses if x],
        currencies=[x for x in currencies if x]
    )

@router.put("/{id}", response_model=HoldingsEventOut)
def update_event(id: int, update: HoldingsEventUpdate, db: Session = Depends(get_db)):
    evt = db.get(HoldingsEvent, id)
    if not evt:
        raise HTTPException(404, "Event not found")
        
    if update.description is not None: evt.description = update.description
    if update.input_currency is not None: evt.input_currency = update.input_currency
    if update.input_amount is not None: evt.input_amount = update.input_amount
    if update.status is not None: evt.status = update.status
    if update.notes is not None: evt.notes = update.notes
    if update.event_date is not None: evt.event_date = update.event_date
    
    evt.last_updated_dttm = datetime.utcnow()
    db.commit()
    db.refresh(evt)
    
    # Re-fetch for full details
    # Reuse list logic locally or just query
    # Doing a simple query for response
    # We need joined names.
    res = db.execute(
        select(
            HoldingsEvent,
            Holding.holdings_name,
            HoldingsEventsConfig.holdings_events_name,
            HoldingsTypeConfig.holdings_type_name,
            HoldingsClassConfig.holdings_class_name
        ).join(
            Holding, HoldingsEvent.holdings_id == Holding.holdings_id
        ).join(
            HoldingsEventsConfig, HoldingsEvent.holdings_events_config_id == HoldingsEventsConfig.holdings_events_config_id
        ).join(
            HoldingsTypeConfig, Holding.holdings_type_config_id == HoldingsTypeConfig.holdings_type_config_id, isouter=True
        ).join(
            HoldingsClassConfig, Holding.holdings_class_config_id == HoldingsClassConfig.holdings_class_config_id, isouter=True
        ).where(HoldingsEvent.holdings_events_id == id)
    ).first()
    
    (evt, h_name, e_name, t_name, c_name) = res
    return HoldingsEventOut(
            holdings_events_id=evt.holdings_events_id,
            holdings_id=evt.holdings_id,
            holdings_name=h_name,
            holdings_type_name=t_name,
            holdings_class_name=c_name,
            event_name=e_name,
            event_date=evt.event_date,
            input_currency=evt.input_currency,
            input_amount=evt.input_amount,
            amount_usd=evt.amount_usd,
            amount_inr=evt.amount_inr,
            description=evt.description,
            status=evt.status,
            notes=evt.notes,
            created_dttm=evt.created_dttm
    )

@router.delete("/{id}")
def delete_event(id: int, db: Session = Depends(get_db)):
    evt = db.get(HoldingsEvent, id)
    if not evt:
        raise HTTPException(404, "Event not found")
    
    db.delete(evt)
    db.commit()
    return {"message": "Deleted successfully"}
