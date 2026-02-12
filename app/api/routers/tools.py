from typing import List
from fastapi import APIRouter
from pydantic import BaseModel

from app.promote_staging import normalize_description

router = APIRouter(prefix="/tools")

class NormalizeRequest(BaseModel):
    descriptions: List[str]

class NormalizeResponse(BaseModel):
    normalized: List[str]

@router.post("/normalize", response_model=NormalizeResponse)
def normalize_descriptions(payload: NormalizeRequest):
    results = [normalize_description(d) for d in payload.descriptions]
    return NormalizeResponse(normalized=results)
