from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import yaml
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.schemas.staging import StagingLoadResponse, StagingRowOut, StagingRowsPage
from app.ingestion import load_csv_to_staging
from app.models import Account, Staging
from app.promote_staging import promote_staging_records

router = APIRouter(prefix="/staging", tags=["Staging"])


def _account_format_map_path() -> Path:
    # configurable for Docker
    return Path(os.getenv("ACCOUNT_FORMAT_MAP_PATH", "config/statement_formats/account_format_map.yaml"))


def _load_account_format_map() -> dict[str, str]:
    p = _account_format_map_path()
    if not p.exists():
        return {}
    data = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    # support either {"ACCOUNT": "format_id"} or {"mappings":[{"account_name":..,"format_id":..}]}
    if isinstance(data, dict) and "mappings" in data and isinstance(data["mappings"], list):
        out = {}
        for r in data["mappings"]:
            if not isinstance(r, dict):
                continue
            a = str(r.get("account_name", "")).strip()
            f = str(r.get("format_id", "")).strip()
            if a and f:
                out[a] = f
        return out
    if isinstance(data, dict):
        return {str(k).strip(): str(v).strip() for k, v in data.items() if str(k).strip() and str(v).strip()}
    return {}


def _resolve_format_id(db: Session, account_name: str, format_id: Optional[str]) -> str:
    if format_id and format_id.strip():
        return format_id.strip()

    # Try config map
    mp = _load_account_format_map()
    if account_name in mp:
        return mp[account_name]

    # If account has a column for this in future, you can uncomment:
    # acct = db.execute(select(Account).where(Account.account_name == account_name)).scalar_one_or_none()
    # if acct and getattr(acct, "statement_format_id", None):
    #     return str(acct.statement_format_id)

    raise HTTPException(
        status_code=400,
        detail=f"format_id is required for account '{account_name}'. Configure it in {str(_account_format_map_path())}.",
    )


@router.get("/formats")
def list_account_formats(db: Session = Depends(get_db)):
    """Return mapping of account_name -> format_id for UI dropdown/auto-select."""
    mp = _load_account_format_map()
    # also return accounts to help UI show options
    accounts = db.execute(select(Account.account_name).order_by(Account.account_name.asc())).scalars().all()
    return {"mappings": [{"account_name": a, "format_id": mp.get(a)} for a in accounts]}


@router.get("/pending-accounts", response_model=list[str])
def get_pending_accounts(db: Session = Depends(get_db)):
    """Return distinct accounts that have pending/unresolved records."""
    stmt = (
        select(Staging.account_name)
        .where(Staging.processed_status.in_(["PENDING", "MISSING", "MULTIPLE"]))
        .distinct()
        .order_by(Staging.account_name)
    )
    return db.execute(stmt).scalars().all()


@router.get("/", response_model=StagingRowsPage)
def list_staging_rows(
    db: Session = Depends(get_db),
    status: Optional[str] = Query(None, description="Comma-separated processed_status filters"),
    account_names: Optional[str] = Query(None, description="Comma-separated account values"),
    batch_id: Optional[int] = Query(None),
    file_name: Optional[str] = Query(None),
    limit: int = Query(200, ge=1, le=5000),
    offset: int = Query(0, ge=0),
):
    stmt = select(Staging)
    where = []

    if status:
        sts = [s.strip() for s in status.split(",") if s.strip()]
        where.append(Staging.processed_status.in_(sts))
    if account_names:
        accts = [a.strip() for a in account_names.split(",") if a.strip()]
        where.append(Staging.account_name.in_(accts))
    if batch_id is not None:
        where.append(Staging.batch_id == batch_id)
    if file_name:
        where.append(Staging.file_name == file_name)

    for w in where:
        stmt = stmt.where(w)

    total = db.execute(select(func.count()).select_from(stmt.subquery())).scalar_one()
    stmt = stmt.order_by(Staging.transaction_date.desc(), Staging.transaction_staging_id.desc()).limit(limit).offset(offset)
    rows = db.execute(stmt).scalars().all()

    return StagingRowsPage(total=total, limit=limit, offset=offset, rows=[StagingRowOut.model_validate(r) for r in rows])


@router.post("/upload", response_model=StagingLoadResponse)
async def upload_and_load(
    db: Session = Depends(get_db),
    account_name: str = Form(..., description="Account name to associate the statement with"),
    format_id: Optional[str] = Form(None, description="Statement format id (YAML name without .yaml). Optional if account has a configured default."),
    currency_override: Optional[str] = Form(None),
    file: UploadFile = File(...),
):
    # Guard account exists
    acct = db.execute(select(Account).where(Account.account_name == account_name)).scalar_one_or_none()
    if not acct:
        raise HTTPException(status_code=400, detail=f"account_name not found: {account_name}")

    fmt = _resolve_format_id(db, account_name, format_id)

    # Save file to temp path inside container/process
    intake_dir = Path(os.getenv("STAGING_UPLOAD_DIR", "data/intake"))
    intake_dir.mkdir(parents=True, exist_ok=True)
    tmp_path = intake_dir / file.filename

    content = await file.read()
    tmp_path.write_bytes(content)

    res = load_csv_to_staging(
        db,
        format_id=fmt,
        csv_path=str(tmp_path),
        account_name=account_name,
        currency_override=currency_override,
    )
    return StagingLoadResponse(
        batch_id=res.batch_id,
        rows_read=res.rows_read,
        rows_inserted=res.rows_inserted,
        file_name=res.file_name,
        account_name=account_name,
        format_id=fmt,
    )


@router.post("/promote")
def promote(
    db: Session = Depends(get_db),
    batch_id: Optional[int] = Query(None),
    file_name: Optional[str] = Query(None),
    account_name: Optional[str] = Query(None),
    include_statuses: str = Query("PENDING,MISSING,MULTIPLE", description="Which staging statuses to process"),
    limit: int = Query(5000, ge=1, le=50000),
):
    statuses = [s.strip().upper() for s in include_statuses.split(",") if s.strip()]
    return promote_staging_records(
        db,
        batch_id=batch_id,
        file_name=file_name,
        account_name=account_name,
        include_statuses=statuses,
        limit=limit,
    )
