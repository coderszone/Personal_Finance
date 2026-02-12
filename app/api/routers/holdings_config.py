from __future__ import annotations
import os
import shutil
import tempfile
from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy import select, func, or_
from sqlalchemy.orm import Session, joinedload
from sqlalchemy.exc import IntegrityError

from app.api.deps import get_db
from app.models import (
    HoldingsTypeConfig,
    HoldingsClassConfig,
    HoldingsEventsConfig,
    HoldingsTypeClassEventConfig
)
from app.api.schemas.holdings_config import (
    HoldingsTypePage, HoldingsTypeOut, HoldingsTypeCreate, HoldingsTypeUpdate,
    HoldingsClassPage, HoldingsClassOut, HoldingsClassCreate, HoldingsClassUpdate,
    HoldingsEventPage, HoldingsEventOut, HoldingsEventCreate, HoldingsEventUpdate,
    HoldingsRulePage, HoldingsRuleOut, HoldingsRuleCreate, HoldingsRuleUpdate
)
from app.services.holdings_config_loader import (
    load_simple_config_table,
    load_rules_config_table,
    load_yaml_config
)

router = APIRouter(prefix="/holdings-config", tags=["Holdings Configuration"])

# Helper for Config Loading
def get_holdings_config() -> Dict[str, Any]:
    # localized config path relative to app root
    path = os.path.join("config", "holdings_formats", "holdings_config.yaml")
    if not os.path.exists(path):
        raise FileNotFoundError(f"Config file not found: {path}")
    return load_yaml_config(path)

def save_upload_file_tmp(upload_file: UploadFile) -> str:
    try:
        suffix = os.path.splitext(upload_file.filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            shutil.copyfileobj(upload_file.file, tmp)
            tmp_path = tmp.name
        return tmp_path
    finally:
        upload_file.file.close()

# -----------------------------------------------------------------------------
# Holdings Type Config
# -----------------------------------------------------------------------------
@router.get("/types", response_model=HoldingsTypePage)
def list_holdings_types(
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None, description="Search by name"),
    limit: int = 50,
    offset: int = 0
):
    stmt = select(HoldingsTypeConfig)
    if q:
        stmt = stmt.where(func.upper(HoldingsTypeConfig.holdings_type_name).like(f"%{q.upper()}%"))
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(HoldingsTypeConfig.holdings_type_name).limit(limit).offset(offset)
    rows = db.scalars(stmt).all()
    return {"total": total, "limit": limit, "offset": offset, "rows": rows}

@router.post("/types", response_model=HoldingsTypeOut)
def create_holdings_type(item: HoldingsTypeCreate, db: Session = Depends(get_db)):
    obj = HoldingsTypeConfig(**item.model_dump())
    db.add(obj)
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Name already exists")

@router.put("/types/{id}", response_model=HoldingsTypeOut)
def update_holdings_type(id: int, item: HoldingsTypeUpdate, db: Session = Depends(get_db)):
    obj = db.get(HoldingsTypeConfig, id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    
    data = item.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(obj, k, v)
    
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Name already exists")

@router.delete("/types/{id}")
def delete_holdings_type(id: int, db: Session = Depends(get_db)):
    obj = db.get(HoldingsTypeConfig, id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(obj)
    try:
        db.commit()
        return {"ok": True}
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot delete: referenced by other records")

@router.post("/types/upload")
def upload_holdings_types_csv(
    file: UploadFile = File(...),
    dry_run: bool = Form(False),
    truncate: bool = Form(False),
    db: Session = Depends(get_db)
):
    tmp_path = save_upload_file_tmp(file)
    try:
        config = get_holdings_config()
        stats = load_simple_config_table(
            db=db,
            csv_path=tmp_path,
            table_name="holdings_type_config",
            config=config,
            dry_run=dry_run,
            truncate=truncate
        )
        return {"success": True, **stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# -----------------------------------------------------------------------------
# Holdings Class Config
# -----------------------------------------------------------------------------
@router.get("/classes", response_model=HoldingsClassPage)
def list_holdings_classes(
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None, description="Search by name"),
    limit: int = 50,
    offset: int = 0
):
    stmt = select(HoldingsClassConfig)
    if q:
        stmt = stmt.where(func.upper(HoldingsClassConfig.holdings_class_name).like(f"%{q.upper()}%"))
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(HoldingsClassConfig.holdings_class_name).limit(limit).offset(offset)
    rows = db.scalars(stmt).all()
    return {"total": total, "limit": limit, "offset": offset, "rows": rows}

@router.post("/classes", response_model=HoldingsClassOut)
def create_holdings_class(item: HoldingsClassCreate, db: Session = Depends(get_db)):
    obj = HoldingsClassConfig(**item.model_dump())
    db.add(obj)
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Name already exists")

@router.put("/classes/{id}", response_model=HoldingsClassOut)
def update_holdings_class(id: int, item: HoldingsClassUpdate, db: Session = Depends(get_db)):
    obj = db.get(HoldingsClassConfig, id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    
    data = item.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(obj, k, v)
    
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Name already exists")

@router.delete("/classes/{id}")
def delete_holdings_class(id: int, db: Session = Depends(get_db)):
    obj = db.get(HoldingsClassConfig, id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(obj)
    try:
        db.commit()
        return {"ok": True}
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot delete: referenced by other records")

@router.post("/classes/upload")
def upload_holdings_classes_csv(
    file: UploadFile = File(...),
    dry_run: bool = Form(False),
    truncate: bool = Form(False),
    db: Session = Depends(get_db)
):
    tmp_path = save_upload_file_tmp(file)
    try:
        config = get_holdings_config()
        stats = load_simple_config_table(
            db=db,
            csv_path=tmp_path,
            table_name="holdings_class_config",
            config=config,
            dry_run=dry_run,
            truncate=truncate
        )
        return {"success": True, **stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# -----------------------------------------------------------------------------
# Holdings Events Config
# -----------------------------------------------------------------------------
@router.get("/events", response_model=HoldingsEventPage)
def list_holdings_events(
    db: Session = Depends(get_db),
    q: Optional[str] = Query(None, description="Search by name"),
    calc_type: Optional[str] = Query(None, description="Filter by Calc Type"),
    limit: int = 50,
    offset: int = 0
):
    stmt = select(HoldingsEventsConfig)
    if q:
        stmt = stmt.where(func.upper(HoldingsEventsConfig.holdings_events_name).like(f"%{q.upper()}%"))
    if calc_type:
        stmt = stmt.where(HoldingsEventsConfig.event_calc_type == calc_type)
    
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(HoldingsEventsConfig.holdings_events_name).limit(limit).offset(offset)
    rows = db.scalars(stmt).all()
    return {"total": total, "limit": limit, "offset": offset, "rows": rows}

@router.post("/events", response_model=HoldingsEventOut)
def create_holdings_event(item: HoldingsEventCreate, db: Session = Depends(get_db)):
    obj = HoldingsEventsConfig(**item.model_dump())
    db.add(obj)
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Name already exists")

@router.put("/events/{id}", response_model=HoldingsEventOut)
def update_holdings_event(id: int, item: HoldingsEventUpdate, db: Session = Depends(get_db)):
    obj = db.get(HoldingsEventsConfig, id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    
    data = item.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(obj, k, v)
    
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Name already exists")

@router.delete("/events/{id}")
def delete_holdings_event(id: int, db: Session = Depends(get_db)):
    obj = db.get(HoldingsEventsConfig, id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(obj)
    try:
        db.commit()
        return {"ok": True}
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot delete: referenced by other records")

@router.post("/events/upload")
def upload_holdings_events_csv(
    file: UploadFile = File(...),
    dry_run: bool = Form(False),
    truncate: bool = Form(False),
    db: Session = Depends(get_db)
):
    tmp_path = save_upload_file_tmp(file)
    try:
        config = get_holdings_config()
        stats = load_simple_config_table(
            db=db,
            csv_path=tmp_path,
            table_name="holdings_events_config",
            config=config,
            dry_run=dry_run,
            truncate=truncate
        )
        return {"success": True, **stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# -----------------------------------------------------------------------------
# Holdings Rules (Type-Class-Event) Config
# -----------------------------------------------------------------------------
@router.get("/rules", response_model=HoldingsRulePage)
def list_holdings_rules(
    db: Session = Depends(get_db),
    type_id: Optional[int] = None,
    class_id: Optional[int] = None,
    event_id: Optional[int] = None,
    is_active: Optional[str] = None,
    q: Optional[str] = Query(None, description="Search by rule name"),
    limit: int = 50,
    offset: int = 0
):
    stmt = select(HoldingsTypeClassEventConfig).options(
        joinedload(HoldingsTypeClassEventConfig.holdings_type),
        joinedload(HoldingsTypeClassEventConfig.holdings_class),
        joinedload(HoldingsTypeClassEventConfig.holdings_event)
    )

    if q:
        stmt = stmt.where(func.upper(HoldingsTypeClassEventConfig.holdings_tce_config_name).like(f"%{q.upper()}%"))
    if type_id:
        stmt = stmt.where(HoldingsTypeClassEventConfig.holdings_type_config_id == type_id)
    if class_id:
        stmt = stmt.where(HoldingsTypeClassEventConfig.holdings_class_config_id == class_id)
    if event_id:
        stmt = stmt.where(HoldingsTypeClassEventConfig.holdings_events_config_id == event_id)
    if is_active:
        stmt = stmt.where(HoldingsTypeClassEventConfig.is_active == is_active)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    stmt = stmt.order_by(HoldingsTypeClassEventConfig.holdings_type_class_event_config_id.desc()).limit(limit).offset(offset)
    
    rows = db.scalars(stmt).all()

    # Map for response
    results = []
    for r in rows:
        out = HoldingsRuleOut.model_validate(r)
        if r.holdings_type:
            out.holdings_type_name = r.holdings_type.holdings_type_name
        if r.holdings_class:
            out.holdings_class_name = r.holdings_class.holdings_class_name
        if r.holdings_event:
            out.holdings_events_name = r.holdings_event.holdings_events_name
        results.append(out)

    return {"total": total, "limit": limit, "offset": offset, "rows": results}

@router.post("/rules", response_model=HoldingsRuleOut)
def create_holdings_rule(item: HoldingsRuleCreate, db: Session = Depends(get_db)):
    obj = HoldingsTypeClassEventConfig(**item.model_dump())
    db.add(obj)
    try:
        db.commit()
        db.refresh(obj)
        return obj
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Database constraint violation (duplicate or invalid FK)")

@router.put("/rules/{id}", response_model=HoldingsRuleOut)
def update_holdings_rule(id: int, item: HoldingsRuleUpdate, db: Session = Depends(get_db)):
    stmt = select(HoldingsTypeClassEventConfig).options(
        joinedload(HoldingsTypeClassEventConfig.holdings_type),
        joinedload(HoldingsTypeClassEventConfig.holdings_class),
        joinedload(HoldingsTypeClassEventConfig.holdings_event)
    ).where(HoldingsTypeClassEventConfig.holdings_type_class_event_config_id == id)
    
    obj = db.scalar(stmt)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    
    data = item.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(obj, k, v)
    
    try:
        db.commit()
        db.refresh(obj)
        
        out = HoldingsRuleOut.model_validate(obj)
        if obj.holdings_type: out.holdings_type_name = obj.holdings_type.holdings_type_name
        if obj.holdings_class: out.holdings_class_name = obj.holdings_class.holdings_class_name
        if obj.holdings_event: out.holdings_events_name = obj.holdings_event.holdings_events_name
        return out

    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Database constraint violation")

@router.delete("/rules/{id}")
def delete_holdings_rule(id: int, db: Session = Depends(get_db)):
    obj = db.get(HoldingsTypeClassEventConfig, id)
    if not obj:
        raise HTTPException(status_code=404, detail="Not found")
    db.delete(obj)
    try:
        db.commit()
        return {"ok": True}
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="Cannot delete: referenced by other records")

@router.post("/rules/upload")
def upload_holdings_rules_csv(
    file: UploadFile = File(...),
    dry_run: bool = Form(False),
    truncate: bool = Form(False),
    db: Session = Depends(get_db)
):
    tmp_path = save_upload_file_tmp(file)
    try:
        config = get_holdings_config()
        stats = load_rules_config_table(
            db=db,
            csv_path=tmp_path,
            config=config,
            dry_run=dry_run,
            truncate=truncate
        )
        return {"success": True, **stats}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
