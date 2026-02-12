from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db
from app.api.schemas.transaction_entries import TransactionEntryCreate, TransactionEntryOut, TransactionEntriesPage
from app.models import TransactionEntry, Account

router = APIRouter(prefix="/transaction-entries", tags=["Transaction Entries"])


@router.post("/", response_model=TransactionEntryOut)
def create_transaction_entry(payload: TransactionEntryCreate, db: Session = Depends(get_db)):
    obj = TransactionEntry(**payload.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    db.refresh(obj)
    return obj


@router.put("/{transaction_id}", response_model=TransactionEntryOut)
def update_transaction_entry(transaction_id: int, payload: TransactionEntryCreate, db: Session = Depends(get_db)):
    # Using TransactionEntryCreate as payload loosely, or we could use specific Update schema
    obj = db.get(TransactionEntry, transaction_id)
    if not obj:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Transaction not found")
    
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(obj, k, v)
    
    db.commit()
    db.refresh(obj)
    return obj



def _split_csv(v: Optional[str]) -> list[str]:
    if not v:
        return []
    return [x.strip() for x in v.split(",") if x.strip()]


@router.get("/", response_model=TransactionEntriesPage)
def list_transaction_entries(
    db: Session = Depends(get_db),
    # Prefer account_names (user-friendly). account_ids kept for backward compatibility.
    account_names: Optional[str] = Query(None, description="Comma-separated account_name values"),
    account_ids: Optional[str] = Query(None, description="Comma-separated account_id values (legacy)"),
    q: Optional[str] = Query(None, description="Case-insensitive search across description/short_description/category/sub_category"),
    category: Optional[str] = Query(None, description="Filter by category"),
    sub_category: Optional[str] = Query(None, description="Filter by sub_category"),
    role: Optional[str] = Query(None, description="Filter by role"),
    year: Optional[int] = Query(None, description="Filter by transaction year"),
    month: Optional[int] = Query(None, ge=1, le=12, description="Filter by transaction month (1-12)"),
    limit: int = Query(200, ge=1, le=5000),
    offset: int = Query(0, ge=0),
):
    stmt = select(TransactionEntry).options(joinedload(TransactionEntry.account_rel))
    where = []

    names = _split_csv(account_names)
    if names:
        # Join Account to filter by name
        stmt = stmt.join(TransactionEntry.account_rel)
        where.append(Account.account_name.in_(names))

    ids = _split_csv(account_ids)
    if ids:
        # If your TransactionEntry model doesn't have account_id, ignore safely
        if hasattr(TransactionEntry, "account_id"):
            where.append(TransactionEntry.account_id.in_([int(x) for x in ids]))

    if year is not None:
        where.append(func.extract("year", TransactionEntry.transaction_date) == year)
    if month is not None:
        where.append(func.extract("month", TransactionEntry.transaction_date) == month)
    
    if category:
        where.append(TransactionEntry.category == category)
    if sub_category:
        where.append(TransactionEntry.sub_category == sub_category)
    if role:
        where.append(TransactionEntry.role == role)

    if q:
        like = f"%{q.strip()}%"
        where.append(
            func.upper(
                func.coalesce(TransactionEntry.description, "")
                + " "
                + func.coalesce(TransactionEntry.short_description, "")
                + " "
                + func.coalesce(TransactionEntry.category, "")
                + " "
                + func.coalesce(TransactionEntry.sub_category, "")
            ).like(func.upper(like))
        )

    if where:
        for w in where:
            stmt = stmt.where(w)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    stmt = stmt.order_by(TransactionEntry.transaction_date.desc(), TransactionEntry.transaction_id.desc()).limit(limit).offset(offset)

    rows = db.execute(stmt).scalars().all()
    return TransactionEntriesPage(
        total=total,
        limit=limit,
        offset=offset,
        rows=[TransactionEntryOut.model_validate(r) for r in rows],
    )


@router.get("/filter-options")
def get_filter_options(db: Session = Depends(get_db)):
    """Return distinct values for filters."""
    roles = db.execute(select(TransactionEntry.role).distinct().order_by(TransactionEntry.role)).scalars().all()
    categories = db.execute(select(TransactionEntry.category).distinct().order_by(TransactionEntry.category)).scalars().all()
    sub_categories = db.execute(select(TransactionEntry.sub_category).distinct().order_by(TransactionEntry.sub_category)).scalars().all()
    
    return {
        "roles": [r for r in roles if r],
        "categories": [c for c in categories if c],
        "sub_categories": [s for s in sub_categories if s],
    }
