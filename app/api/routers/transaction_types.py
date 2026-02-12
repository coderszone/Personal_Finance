from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db
from app.api.schemas.transaction_types import (
    TransactionTypeCreate,
    TransactionTypeOut,
    TransactionTypeUpdate,
    TransactionTypesPage,
)
from app.models import Account, TransactionType

router = APIRouter(prefix="/transaction-types", tags=["Transaction Types"])


def _split_csv(v: Optional[str]) -> list[str]:
    if not v:
        return []
    return [x.strip() for x in v.split(",") if x.strip()]


@router.get("/", response_model=TransactionTypesPage)
def list_transaction_types(
    db: Session = Depends(get_db),
    account_names: Optional[str] = Query(None, description="Comma-separated account_name values"),
    category: Optional[str] = Query(None),
    subcategory: Optional[str] = Query(None),
    q: Optional[str] = Query(None, description="Case-insensitive search on description"),
    limit: int = Query(200, ge=1, le=5000),
    offset: int = Query(0, ge=0),
):
    stmt = select(TransactionType).outerjoin(Account, TransactionType.account_id == Account.account_id)
    where = []

    names = _split_csv(account_names)
    if names:
        # We can filter on the joined Account table directly now
        where.append(Account.account_name.in_(names))

    if category:
        where.append(func.upper(TransactionType.category) == category.strip().upper())
    if subcategory:
        where.append(func.upper(TransactionType.subcategory) == subcategory.strip().upper())
    if q:
        like = f"%{q.strip()}%"
        where.append(func.upper(TransactionType.description).like(func.upper(like)))

    for w in where:
        stmt = stmt.where(w)

    # Count query: distinct might be needed if join multiples, but here 1:1 or N:1, so count ok.
    # Actually count(stmt.subquery()) is safer.
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    
    stmt = stmt.order_by(Account.account_name.asc(), TransactionType.description.asc()).limit(limit).offset(offset)
    # Eager load account_rel to avoid N+1 when accessing .account_name property in schema
    stmt = stmt.options(joinedload(TransactionType.account_rel))
    
    rows = db.scalars(stmt).all()
    return TransactionTypesPage(total=total, limit=limit, offset=offset, rows=[TransactionTypeOut.model_validate(r) for r in rows])


@router.post("/", response_model=TransactionTypeOut)
def create_transaction_type(payload: TransactionTypeCreate, db: Session = Depends(get_db)):
    # Guard account exists
    acct = db.execute(select(Account).where(Account.account_name == payload.account_name)).scalar_one_or_none()
    if not acct:
        raise HTTPException(status_code=400, detail=f"account_name not found: {payload.account_name}")

    obj = TransactionType(
        account_id=acct.account_id,
        description=payload.description,
        category=payload.category,
        subcategory=payload.subcategory,
        short_description=payload.short_description,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return TransactionTypeOut.model_validate(obj)


@router.put("/{transaction_type_id}", response_model=TransactionTypeOut)
def update_transaction_type(transaction_type_id: int, payload: TransactionTypeUpdate, db: Session = Depends(get_db)):
    # Load with relation for property access
    obj = db.scalar(select(TransactionType).options(joinedload(TransactionType.account_rel)).where(TransactionType.acct_tran_desc_category_role_map_config_id == transaction_type_id))
    
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")

    if payload.account_name is not None and payload.account_name != obj.account_name:
        acct = db.execute(select(Account).where(Account.account_name == payload.account_name)).scalar_one_or_none()
        if not acct:
            raise HTTPException(status_code=400, detail=f"account_name not found: {payload.account_name}")
        # obj.account_name = payload.account_name  <-- REMOVED
        obj.account_id = acct.account_id

    for f in ["description", "category", "subcategory", "short_description"]:
        v = getattr(payload, f)
        if v is not None:
            setattr(obj, f, v)

    db.commit()
    db.refresh(obj)
    return TransactionTypeOut.model_validate(obj)


@router.delete("/{transaction_type_id}")
def delete_transaction_type(transaction_type_id: int, db: Session = Depends(get_db)):
    obj = db.get(TransactionType, transaction_type_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(obj)
    db.commit()
    return {"ok": True}


from fastapi import UploadFile, File, Form
from app.services.transaction_type_loader import load_transaction_types_csv

@router.post("/upload")
def upload_transaction_types_csv(
    file: UploadFile = File(...),
    accounts: str = Form(..., description="Comma-separated account names"),
    dry_run: bool = Form(False),
    db: Session = Depends(get_db)
):
    """
    Bulk upload transaction types via CSV.
    """
    acct_list = _split_csv(accounts)
    if not acct_list:
        raise HTTPException(status_code=400, detail="No accounts provided")

    # verify accounts exist
    for a in acct_list:
        if not db.execute(select(Account).where(Account.account_name == a)).scalar_one_or_none():
            raise HTTPException(status_code=400, detail=f"Account not found: {a}")

    try:
        # file.file is a SpooledTemporaryFile which is file-like.
        # pandas read_csv accepts file-like.
        result = load_transaction_types_csv(
            db=db,
            csv_file=file.file,
            accounts=acct_list,
            dry_run=dry_run,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
