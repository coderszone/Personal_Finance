from __future__ import annotations

import tempfile
import shutil
import os
from typing import Optional

from fastapi import APIRouter, Depends, Query, HTTPException, UploadFile, File, Form
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db
from app.api.schemas.holdings import (
    HoldingCreate, 
    HoldingUpdate, 
    HoldingOut, 
    HoldingsPage,
    UploadResult
)
from app.models import (
    Holding, 
    HoldingsTypeConfig, 
    HoldingsClassConfig, 
    Account
)
from app.services.holdings_service import process_holdings_upload

router = APIRouter(prefix="/holdings", tags=["Holdings Master"])

@router.get("/", response_model=HoldingsPage)
def list_holdings(
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None),
    type_id: Optional[int] = Query(None),
    class_id: Optional[int] = Query(None),
    account_id: Optional[int] = Query(None),
    limit: int = Query(100),
    offset: int = Query(0),
    sort_by: Optional[str] = Query(None),
    sort_desc: bool = Query(False)
):
    stmt = (
        select(Holding)
        .options(
            joinedload(Holding.holdings_type),
            joinedload(Holding.holdings_class),
            joinedload(Holding.account),
            # joinedload(Holding.holdings_associated_with) removed
        )
    )

    if q:
        search = f"%{q.strip().upper()}%"
        stmt = stmt.where(
            or_(
                func.upper(Holding.holdings_name).like(search),
                func.upper(Holding.description).like(search)
            )
        )
    
    if type_id:
        stmt = stmt.where(Holding.holdings_type_config_id == type_id)
    if class_id:
        stmt = stmt.where(Holding.holdings_class_config_id == class_id)
    if account_id:
        stmt = stmt.where(Holding.account_id == account_id)
        
    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    
    # Sorting
    if sort_by:
        # Map sort keys to columns. 
        # For related fields, we might need explicit joins if not already implied (but joinedload doesn't guarantee accessible for order_by unless joined)
        # However, for simple cases, let's just add joins if needed.
        if sort_by == 'holdings_type_name':
            stmt = stmt.join(Holding.holdings_type)
            col = HoldingsTypeConfig.holdings_type_name
        elif sort_by == 'holdings_class_name':
            stmt = stmt.join(Holding.holdings_class)
            col = HoldingsClassConfig.holdings_class_name
        elif sort_by == 'account_name':
            stmt = stmt.join(Holding.account)
            col = Account.account_name
        elif sort_by == 'holdings_name':
            col = Holding.holdings_name
        elif sort_by == 'start_date':
            col = Holding.start_date
        elif sort_by == 'is_active':
            col = Holding.is_active
        elif sort_by == 'fully_paid':
            col = Holding.fully_paid
        else:
            col = Holding.holdings_name # Fallback
            
        if sort_desc:
            stmt = stmt.order_by(col.desc())
        else:
            stmt = stmt.order_by(col.asc())
    else:
        stmt = stmt.order_by(Holding.holdings_name)

    stmt = stmt.limit(limit).offset(offset)
    rows = db.execute(stmt).scalars().all()
    
    assoc_ids = {r.holdings_associated_with for r in rows if r.holdings_associated_with}
    assoc_names = {}
    if assoc_ids:
        res = db.execute(select(Holding.holdings_id, Holding.holdings_name).where(Holding.holdings_id.in_(assoc_ids))).all()
        assoc_names = {r.holdings_id: r.holdings_name for r in res}

    results = []
    for r in rows:
        out = HoldingOut(
            **r.__dict__,
            holdings_type_name=r.holdings_type.holdings_type_name if r.holdings_type else None,
            holdings_class_name=r.holdings_class.holdings_class_name if r.holdings_class else None,
            account_name=r.account.account_name if r.account else None,
            associated_with_holdings_name=assoc_names.get(r.holdings_associated_with)
        )
        results.append(out)

    return HoldingsPage(total=total, limit=limit, offset=offset, rows=results)


@router.post("/", response_model=HoldingOut)
def create_holding(payload: HoldingCreate, db: Session = Depends(get_db)):
    # Check duplicate name
    exists = db.scalar(select(Holding).where(func.upper(Holding.holdings_name) == payload.holdings_name.upper()))
    if exists:
        raise HTTPException(400, "Holding with this name already exists")
        
    obj = Holding(**payload.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj # Response model handles fetching relations? 
    # Wait, simple refresh won't load relations. 
    # Need to re-query or client usually just needs success.
    # Let's return the basic obj, Pydantic will allow relation fields to be None by default.


@router.put("/{holdings_id}", response_model=HoldingOut)
def update_holding(holdings_id: int, payload: HoldingUpdate, db: Session = Depends(get_db)):
    obj = db.get(Holding, holdings_id)
    if not obj:
        raise HTTPException(404, "Holding not found")
        
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
        
    db.commit()
    db.refresh(obj)
    return obj


@router.delete("/{holdings_id}")
def delete_holding(holdings_id: int, db: Session = Depends(get_db)):
    obj = db.get(Holding, holdings_id)
    if not obj:
        raise HTTPException(404, "Holding not found")
    
    db.delete(obj)
    db.commit()
    return {"success": True}


@router.post("/upload", response_model=UploadResult)
async def upload_holdings(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    valid_exts = {'.csv', '.xls', '.xlsx'}
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in valid_exts:
        raise HTTPException(400, f"Invalid file extension. Allowed: {valid_exts}")
        
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name
        
    try:
        # Determine strict or not? we reuse the service function which expects a file object usually 
        # but pandas read_* can take path string. 
        # My service signature: `file_obj: BinaryIO` (or path string if pandas allows, checking impl)
        # Service impl: `if filename.endswith('.csv'): df = pd.read_csv(file_obj)`
        # `read_csv` accepts path or buffer.
        # But I typed it `BinaryIO` which implies buffer.
        # Let's pass the open file from tmp path to be safe/consistent.
        with open(tmp_path, 'rb') as f:
            result = process_holdings_upload(db, f, file.filename)
            return result
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
