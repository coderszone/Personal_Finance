from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException, UploadFile, File
from sqlalchemy.orm import Session
from sqlalchemy import select, func, or_, delete

from app.api.deps import get_db
from app.models import HoldingsEventsStaging
from app.api.schemas.holdings_staging import (
    HoldingStagingOut,
    StagingPage,
    UploadResult,
    FilterOptions
)
from app.services.holdings_staging_service import process_holdings_events_upload

router = APIRouter(prefix="/holdings-staging", tags=["Holdings Staging"])

@router.get("/filters", response_model=FilterOptions)
def get_staging_filters(db: Session = Depends(get_db)):
    # Distinct Holdings
    holdings = db.execute(select(HoldingsEventsStaging.holdings_name).distinct().order_by(HoldingsEventsStaging.holdings_name)).scalars().all()
    # Distinct Status
    statuses = db.execute(select(HoldingsEventsStaging.status).distinct().order_by(HoldingsEventsStaging.status)).scalars().all()
    # Distinct Currency
    currencies = db.execute(select(HoldingsEventsStaging.input_currency).distinct().order_by(HoldingsEventsStaging.input_currency)).scalars().all()
    
    return FilterOptions(
        holdings_names=[h for h in holdings if h],
        statuses=[s for s in statuses if s],
        currencies=[c for c in currencies if c]
    )

@router.post("/load", response_model=UploadResult)
async def load_holdings_events(
    format_id: str = Query(..., description="Format ID (e.g. sheetname_holdings_columns_events_xlsx_v1)"),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    if not file.filename.lower().endswith('.xlsx'):
        raise HTTPException(400, "Only .xlsx files are supported")
        
    # Read file into memory/temp
    # Service expects file-like object. 
    # UploadFile.file IS a SpooledTemporaryFile which works with pandas normally.
    try:
        result = process_holdings_events_upload(db, file.file, format_id)
        return result
    except ValueError as ve:
        raise HTTPException(400, str(ve))
    except Exception as e:
        raise HTTPException(500, f"Internal Error: {str(e)}")

@router.get("/rows", response_model=StagingPage)
def list_staging_rows(
    db: Session = Depends(get_db),
    status: Optional[List[str]] = Query(None),
    holdings_name: Optional[str] = Query(None),
    event_date_from: Optional[str] = Query(None),
    event_date_to: Optional[str] = Query(None),
    event_name: Optional[str] = Query(None),
    q: Optional[str] = Query(None),
    input_currency: Optional[str] = Query(None),
    limit: int = Query(100),
    offset: int = Query(0),
    sort_by: Optional[str] = Query(None),
    sort_dir: Optional[str] = Query('desc')
):
    stmt = select(HoldingsEventsStaging)
    
    if status:
        stmt = stmt.where(HoldingsEventsStaging.status.in_(status))
    
    if holdings_name:
        stmt = stmt.where(HoldingsEventsStaging.holdings_name == holdings_name)
        
    if input_currency:
        stmt = stmt.where(HoldingsEventsStaging.input_currency == input_currency)
        
    if event_name:
        stmt = stmt.where(func.upper(HoldingsEventsStaging.holdings_events_name).like(f"%{event_name.upper()}%"))
        
    if event_date_from:
        stmt = stmt.where(HoldingsEventsStaging.event_date >= event_date_from)
    if event_date_to:
        stmt = stmt.where(HoldingsEventsStaging.event_date <= event_date_to)
        
    if q:
        search = f"%{q.strip().upper()}%"
        stmt = stmt.where(or_(
            func.upper(HoldingsEventsStaging.holdings_name).like(search),
            func.upper(HoldingsEventsStaging.holdings_events_name).like(search),
            func.upper(HoldingsEventsStaging.description).like(search),
            func.upper(HoldingsEventsStaging.notes).like(search)
        ))

    # Count
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()

    # Sorting
    if sort_by:
        col = None
        if sort_by == 'event_date':
            col = HoldingsEventsStaging.event_date
        elif sort_by == 'holdings_name':
            col = HoldingsEventsStaging.holdings_name
        elif sort_by == 'holdings_events_name':
            col = HoldingsEventsStaging.holdings_events_name
        elif sort_by == 'status':
            col = HoldingsEventsStaging.status
        elif sort_by == 'created_dttm':
            col = HoldingsEventsStaging.created_dttm
        
        if col is not None:
            if sort_dir == 'asc':
                stmt = stmt.order_by(col.asc())
            else:
                stmt = stmt.order_by(col.desc())
    else:
        stmt = stmt.order_by(HoldingsEventsStaging.created_dttm.desc()) # Default

    stmt = stmt.limit(limit).offset(offset)
    rows = db.execute(stmt).scalars().all()
    
    return StagingPage(rows=rows, total=total, limit=limit, offset=offset)

@router.delete("/rows")
def delete_staging_rows(
    db: Session = Depends(get_db),
    status: Optional[str] = Query(None, description="Filter by status (e.g. PENDING, ERROR)"),
    holdings_name: Optional[str] = Query(None),
    confirm: bool = Query(False)
):
    if not confirm:
        raise HTTPException(400, "Must set confirm=true to delete rows")
        
    stmt = delete(HoldingsEventsStaging)
    
    # If no filters, delete ALL? That's dangerous but requested "Allow delete by status and/or holdings_name (bulk clear)".
    # If both None, maybe we should require at least one or require explicit 'all'?
    # User said "Clear staging ... allows clearing by status/holdings_name". 
    # Usually "Clear Staging" means delete all. I'll allow it if confirmed.
    
    if status:
        stmt = stmt.where(HoldingsEventsStaging.status == status)
    if holdings_name:
        stmt = stmt.where(HoldingsEventsStaging.holdings_name == holdings_name)
        
    # Execute
    res = db.execute(stmt)
    db.commit()
    
    return {"success": True, "deleted_count": res.rowcount}

@router.post("/promote")
def promote_staging(
    db: Session = Depends(get_db)
):
    from app.services.holdings_promotion_service import promote_staging_data
    return promote_staging_data(db)
