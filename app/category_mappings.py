# app/category_mappings.py
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CategoryMappingConfig


class CategoryMappingsService:
    def __init__(self, db: Session):
        self.db = db

    def exists_pair(
        self,
        *,
        category: str,
        subcategory: str,
        active_only: bool = True,
    ) -> bool:
        stmt = select(CategoryMappingConfig).where(
            CategoryMappingConfig.category == category,
            CategoryMappingConfig.subcategory == subcategory,
        )

        if active_only:
            stmt = stmt.where(CategoryMapping.active == "Y")

        return self.db.execute(stmt).scalar_one_or_none() is not None

    def create_category_mapping(
        self,
        *,
        category: str,
        subcategory: str,
        role: str | None = None,
        sub_role: str | None = None,
        active: str = "Y",
        notes: str | None = None,
    ) -> CategoryMappingConfig:
        obj = CategoryMappingConfig(
            category=category,
            subcategory=subcategory,
            role=role,
            sub_role=sub_role,
            active=active,
            notes=notes,
        )
        self.db.add(obj)
        self.db.flush()
        return obj

    def delete_category_mapping(self, category: str, subcategory: str) -> bool:
        stmt = select(CategoryMappingConfig).where(
            CategoryMappingConfig.category == category,
            CategoryMappingConfig.subcategory == subcategory,
        )
        obj = self.db.execute(stmt).scalar_one_or_none()
        if not obj:
            return False
        self.db.delete(obj)
        return True

    def list_all(self, active_only: bool = True):
        stmt = select(CategoryMappingConfig)
        if active_only:
            stmt = stmt.where(CategoryMappingConfig.active == "Y")
        return self.db.execute(stmt).scalars().all()
