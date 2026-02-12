
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CategoryMappingBase(BaseModel):
    category: str = Field(..., max_length=255)
    subcategory: str = Field(..., max_length=255)
    role: Optional[str] = Field(None, max_length=255)
    sub_role: Optional[str] = Field(None, max_length=255)
    active: Optional[str] = Field("Y", max_length=20)
    notes: Optional[str] = Field(None, max_length=2000)


class CategoryMappingCreate(CategoryMappingBase):
    pass


class CategoryMappingUpdate(BaseModel):
    category: Optional[str] = Field(None, max_length=255)
    subcategory: Optional[str] = Field(None, max_length=255)
    role: Optional[str] = Field(None, max_length=255)
    sub_role: Optional[str] = Field(None, max_length=255)
    active: Optional[str] = Field(None, max_length=20)
    notes: Optional[str] = Field(None, max_length=2000)


class CategoryMappingOut(CategoryMappingBase):
    category_mapping_config_id: int
    created_dttm: datetime
    last_updated_dttm: datetime

    # The UI expects sub_category (with underscore)
    sub_category: str = Field(..., serialization_alias="sub_category", validation_alias="subcategory")

    class Config:
        from_attributes = True
        populate_by_name = True


class CategoryMappingsListResponse(BaseModel):
    rows: List[CategoryMappingOut]
