
from typing import List, Dict, Any
from fastapi import APIRouter, HTTPException, Body
from pydantic import BaseModel

from app.services.saved_filter_service import saved_filter_service, SavedFilter

router = APIRouter(prefix="/filters", tags=["Saved Filters"])

class SaveFilterRequest(BaseModel):
    name: str
    payload: Dict[str, Any]

@router.get("/{dashboard}", response_model=List[SavedFilter])
def get_filters(dashboard: str):
    return saved_filter_service.get_filters(dashboard)

@router.post("/{dashboard}", response_model=SavedFilter)
def save_filter(dashboard: str, request: SaveFilterRequest):
    try:
        if not request.name.strip():
             raise HTTPException(status_code=400, detail="Filter name cannot be empty")
        return saved_filter_service.save_filter(dashboard, request.name, request.payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/{dashboard}/{filter_id}")
def delete_filter(dashboard: str, filter_id: str):
    success = saved_filter_service.delete_filter(dashboard, filter_id)
    if not success:
        raise HTTPException(status_code=404, detail="Filter not found")
    return {"status": "success"}
