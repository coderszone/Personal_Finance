from __future__ import annotations

from typing import Optional
from decimal import Decimal

from fastapi import APIRouter, Depends, Query, UploadFile, File, Form, HTTPException
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.schemas.currency_converter import (
    CurrencyConverterOut, 
    CurrencyConverterCreate, 
    CurrencyConverterUpdate,
    CurrencyConverterPage
)
from app.models import ExchangeRate
from app.services.currency_service import CurrencyService

router = APIRouter(prefix="/currency-converter", tags=["Currency Converter"])

@router.get("/", response_model=CurrencyConverterPage)
def list_conversions(
    db: Session = Depends(get_db),
    from_currency: Optional[str] = Query(None),
    to_currency: Optional[str] = Query(None),
    limit: int = 100,
    offset: int = 0,
    sort_by: str = Query("rate_period", pattern="^(rate_period|from_currency|to_currency|conversion_factor|last_updated_dttm)$"),
    sort_order: str = Query("desc", pattern="^(asc|desc)$")
):
    stmt = select(ExchangeRate)
    
    if from_currency:
        stmt = stmt.where(ExchangeRate.from_currency == from_currency)
    if to_currency:
        stmt = stmt.where(ExchangeRate.to_currency == to_currency)
        
    # Dynamic Sorting
    sort_attr = getattr(ExchangeRate, sort_by)
    if sort_order == "desc":
        stmt = stmt.order_by(sort_attr.desc())
    else:
        stmt = stmt.order_by(sort_attr.asc())
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.limit(limit).offset(offset)
    
    rows = db.scalars(stmt).all()
    
    return CurrencyConverterPage(
        rows=[CurrencyConverterOut.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset
    )

@router.post("/", response_model=CurrencyConverterOut)
def create_conversion(payload: CurrencyConverterCreate, db: Session = Depends(get_db)):
    # Standardize currencies
    payload.from_currency = payload.from_currency.upper().strip()
    payload.to_currency = payload.to_currency.upper().strip()
    
    obj = ExchangeRate(**payload.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj

@router.put("/{exchange_rates_id}", response_model=CurrencyConverterOut)
def update_conversion(
    exchange_rates_id: int, 
    payload: CurrencyConverterUpdate,
    db: Session = Depends(get_db)
):
    obj = db.get(ExchangeRate, exchange_rates_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Conversion not found")
        
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
        
    db.commit()
    db.refresh(obj)
    return obj

from fastapi.concurrency import run_in_threadpool

@router.post("/upload")
async def upload_conversions(
    from_currency: str = Form(...),
    to_currency: str = Form(...),
    create_flip: bool = Form(False),
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    svc = CurrencyService(db)
    try:
        content = await file.read()
        count = await run_in_threadpool(
            svc.process_upload,
            file_content=content,
            from_currency=from_currency,
            to_currency=to_currency,
            create_flip=create_flip
        )
        return {"message": "Upload successful", "processed_count": count}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/convert")
def test_convert(
    from_currency: str,
    to_currency: str,
    amount: Decimal,
    date_str: str, # MM/DD/YYYY
    db: Session = Depends(get_db)
):
    svc = CurrencyService(db)
    result = svc.convert_currency_for_MMYY(
        from_currency=from_currency,
        to_currency=to_currency,
        amount=amount,
        transaction_date=date_str
    )
    return {"result": result}
