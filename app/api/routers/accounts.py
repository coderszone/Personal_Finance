from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.schemas.accounts import AccountCreate, AccountOut, AccountUpdate, AccountsListResponse
from app.models import Account

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("/", response_model=AccountsListResponse)
def list_accounts(
    active: Optional[str] = Query(None, description="Filter by active flag (e.g., Y/N)"),
    q: Optional[str] = Query(None, description="Search by account_name or bank_name"),
    db: Session = Depends(get_db),
):
    stmt = select(Account)
    if active:
        stmt = stmt.where(Account.active == active)
    if q:
        like = f"%{q}%"
        stmt = stmt.where((Account.account_name.ilike(like)) | (Account.bank_name.ilike(like)))
    stmt = stmt.order_by(Account.account_name.asc())
    rows = db.execute(stmt).scalars().all()
    return {"rows": rows}


@router.get("/{account_id}", response_model=AccountOut)
def get_account(account_id: int, db: Session = Depends(get_db)):
    obj = db.get(Account, account_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Account not found")
    return obj


@router.post("/", response_model=AccountOut, status_code=status.HTTP_201_CREATED)
def create_account(payload: AccountCreate, db: Session = Depends(get_db)):
    obj = Account(**payload.model_dump())
    db.add(obj)
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.exception("Failed creating account")
        raise HTTPException(status_code=400, detail=str(e))
    db.refresh(obj)
    return obj


@router.put("/{account_id}", response_model=AccountOut)
def update_account(account_id: int, payload: AccountUpdate, db: Session = Depends(get_db)):
    obj = db.get(Account, account_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Account not found")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.exception("Failed updating account")
        raise HTTPException(status_code=400, detail=str(e))
    db.refresh(obj)
    return obj


@router.delete("/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(account_id: int, db: Session = Depends(get_db)):
    obj = db.get(Account, account_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Account not found")
    db.delete(obj)
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.exception("Failed deleting account")
        raise HTTPException(status_code=400, detail=str(e))
    return None
