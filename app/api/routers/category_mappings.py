from __future__ import annotations

import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.api.schemas.category_mappings import (
    CategoryMappingCreate,
    CategoryMappingOut,
    CategoryMappingUpdate,
    CategoryMappingsListResponse,
)
from app.models import CategoryMappingConfig

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/category-mappings", tags=["category_mappings"])


@router.get("/", response_model=CategoryMappingsListResponse)
def list_category_mappings(
    q: Optional[str] = Query(None, description="Search by category/subcategory"),
    category: Optional[str] = Query(None, description="Filter by category (exact match)"),
    subcategory: Optional[str] = Query(None, description="Filter by subcategory (exact match)"),
    active: Optional[str] = Query(None, description="Filter active flag (Y/N)"),
    db: Session = Depends(get_db),
):
    stmt = select(CategoryMappingConfig)
    if active:
        stmt = stmt.where(CategoryMappingConfig.active == active)
    if category:
        stmt = stmt.where(CategoryMappingConfig.category == category)
    if subcategory:
        stmt = stmt.where(CategoryMappingConfig.subcategory == subcategory)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(
            (CategoryMappingConfig.category.ilike(like)) | (CategoryMappingConfig.subcategory.ilike(like))
        )
    stmt = stmt.order_by(CategoryMappingConfig.category.asc(), CategoryMappingConfig.subcategory.asc())
    rows = db.execute(stmt).scalars().all()
    return {"rows": [CategoryMappingOut.model_validate(r) for r in rows]}


@router.get("/{category_mapping_config_id}", response_model=CategoryMappingOut)
def get_category_mapping(category_mapping_config_id: int, db: Session = Depends(get_db)):
    obj = db.get(CategoryMappingConfig, category_mapping_config_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Category mapping not found")
    return obj


@router.post("/", response_model=CategoryMappingOut, status_code=status.HTTP_201_CREATED)
def create_category_mapping(payload: CategoryMappingCreate, db: Session = Depends(get_db)):
    obj = CategoryMappingConfig(**payload.model_dump())
    db.add(obj)
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.exception("Failed creating category mapping")
        raise HTTPException(status_code=400, detail=str(e))
    db.refresh(obj)
    return obj


@router.put("/{category_mapping_config_id}", response_model=CategoryMappingOut)
def update_category_mapping(category_mapping_config_id: int, payload: CategoryMappingUpdate, db: Session = Depends(get_db)):
    obj = db.get(CategoryMappingConfig, category_mapping_config_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Category mapping not found")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)

    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.exception("Failed updating category mapping")
        raise HTTPException(status_code=400, detail=str(e))
    db.refresh(obj)
    return obj


@router.delete("/{category_mapping_config_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category_mapping(category_mapping_config_id: int, db: Session = Depends(get_db)):
    obj = db.get(CategoryMappingConfig, category_mapping_config_id)
    if not obj:
        raise HTTPException(status_code=404, detail="Category mapping not found")
    db.delete(obj)
    try:
        db.commit()
    except Exception as e:
        db.rollback()
        logger.exception("Failed deleting category mapping")
        raise HTTPException(status_code=400, detail=str(e))
    return None


from fastapi import UploadFile, File, Form
from app.services.category_mapping_loader import load_category_mapping_csv

@router.post("/upload")
def upload_category_mappings_csv(
    file: UploadFile = File(...),
    dry_run: bool = Form(False),
    db: Session = Depends(get_db)
):
    """
    Bulk upload category mappings via CSV.
    """
    try:
        # file.file is a SpooledTemporaryFile which is file-like.
        result = load_category_mapping_csv(
            db=db,
            csv_source=file.file,
            dry_run=dry_run,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
