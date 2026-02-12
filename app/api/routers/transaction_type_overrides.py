from __future__ import annotations

from typing import Optional
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db
from app.api.schemas.transaction_type_overrides import (
    TransactionTypeOverrideCreate,
    TransactionTypeOverrideOut,
    TransactionTypeOverrideUpdate,
    TransactionTypeOverridesPage,
)
from app.models import Account, AcctTDCRMOverrideMapConfig

router = APIRouter(prefix="/transaction-type-overrides", tags=["Transaction Type Overrides"])


def _split_csv(v: Optional[str]) -> list[str]:
    if not v:
        return []
    return [x.strip() for x in v.split(",") if x.strip()]


@router.get("/", response_model=TransactionTypeOverridesPage)
def list_transaction_type_overrides(
    db: Session = Depends(get_db),
    account_names: Optional[str] = Query(None, description="Comma-separated account_name values"),
    category: Optional[str] = Query(None),
    subcategory: Optional[str] = Query(None),
    role: Optional[str] = Query(None),
    q: Optional[str] = Query(None, description="Case-insensitive search on description/category/notes"),
    limit: int = Query(200, ge=1, le=5000),
    offset: int = Query(0, ge=0),
):
    stmt = select(AcctTDCRMOverrideMapConfig).options(joinedload(AcctTDCRMOverrideMapConfig.account_rel))
    where = []

    names = _split_csv(account_names)
    if names:
        # Resolve to IDs
        acct_ids = db.execute(select(Account.account_id).where(Account.account_name.in_(names))).scalars().all()
        if acct_ids:
             where.append(AcctTDCRMOverrideMapConfig.account_id.in_(acct_ids))
        else:
             where.append(AcctTDCRMOverrideMapConfig.account_id == -1)

    if category:
        where.append(func.upper(AcctTDCRMOverrideMapConfig.category) == category.strip().upper())
    if subcategory:
        where.append(func.upper(AcctTDCRMOverrideMapConfig.subcategory) == subcategory.strip().upper())
    if role:
        where.append(func.upper(AcctTDCRMOverrideMapConfig.role) == role.strip().upper())
    
    if q:
        like = f"%{q.strip()}%"
        where.append(
            func.upper(func.coalesce(AcctTDCRMOverrideMapConfig.description, ""))
            .concat(" ")
            .concat(func.upper(func.coalesce(AcctTDCRMOverrideMapConfig.notes, "")))
            .like(func.upper(like))
        )

    for w in where:
        stmt = stmt.where(w)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    stmt = stmt.order_by(AcctTDCRMOverrideMapConfig.transaction_date.desc(), AcctTDCRMOverrideMapConfig.acct_tdcrm_override_map_config_id.desc()).limit(limit).offset(offset)
    rows = db.execute(stmt).scalars().all()
    return TransactionTypeOverridesPage(total=total, limit=limit, offset=offset, rows=[TransactionTypeOverrideOut.model_validate(r) for r in rows])


@router.post("/", response_model=TransactionTypeOverrideOut)
def create_transaction_type_override(payload: TransactionTypeOverrideCreate, db: Session = Depends(get_db)):
    # Guard account exists
    acct = db.execute(select(Account).where(Account.account_name == payload.account_name)).scalar_one_or_none()
    if not acct:
        raise HTTPException(status_code=400, detail=f"account_name not found: {payload.account_name}")

    obj = AcctTDCRMOverrideMapConfig(**payload.model_dump())
    obj.account_id = acct.account_id
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return TransactionTypeOverrideOut.model_validate(obj)


@router.put("/{override_id}", response_model=TransactionTypeOverrideOut)
def update_transaction_type_override(override_id: int, payload: TransactionTypeOverrideUpdate, db: Session = Depends(get_db)):
    obj = db.get(AcctTDCRMOverrideMapConfig, override_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")

    if payload.account_name is not None and payload.account_name != obj.account_name:
        acct = db.execute(select(Account).where(Account.account_name == payload.account_name)).scalar_one_or_none()
        if not acct:
            raise HTTPException(status_code=400, detail=f"account_name not found: {payload.account_name}")
        
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(obj, k, v)
        
    if payload.account_name:
         # ensure ID is synced if name changed
         acct_obj = db.execute(select(Account).where(Account.account_name == payload.account_name)).scalar_one_or_none()
         if acct_obj:
             obj.account_id = acct_obj.account_id

    db.commit()
    db.refresh(obj)
    return TransactionTypeOverrideOut.model_validate(obj)


@router.delete("/{override_id}")
def delete_transaction_type_override(override_id: int, db: Session = Depends(get_db)):
    obj = db.get(AcctTDCRMOverrideMapConfig, override_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(obj)
    db.commit()
    return {"ok": True}

# Placeholder for upload service
# Need to implement: app.services.transaction_type_override_loader
from app.services.transaction_type_override_loader import load_transaction_type_overrides_csv

@router.post("/upload")
def upload_transaction_type_overrides_csv(
    file: UploadFile = File(...),
    accounts: str = Form(..., description="Comma-separated account names"),
    dry_run: bool = Form(False),
    db: Session = Depends(get_db)
):
    """
    Bulk upload transaction type overrides via CSV.
    """
    acct_list = _split_csv(accounts)
    if not acct_list:
        raise HTTPException(status_code=400, detail="No accounts provided")

    # verify accounts exist
    for a in acct_list:
        if not db.execute(select(Account).where(Account.account_name == a)).scalar_one_or_none():
            raise HTTPException(status_code=400, detail=f"Account not found: {a}")

    try:
        result = load_transaction_type_overrides_csv(
            db=db,
            csv_file=file.file,
            accounts=acct_list,
            dry_run=dry_run,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
