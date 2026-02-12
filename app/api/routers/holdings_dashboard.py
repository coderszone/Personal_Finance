from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from app.api.deps import get_db
from app.schemas.holdings_dashboard import DashboardResponse, HoldingDetailsResponse
from app.services import holdings_dashboard_service

router = APIRouter(
    prefix="/holdings-dashboard",
    tags=["holdings-dashboard"],
    responses={404: {"description": "Not found"}},
)

@router.get("/summary", response_model=DashboardResponse)
def get_dashboard_summary(
    month: str = Query(..., description="Month in YYYY-MM format"),
    currency: str = Query("USD", regex="^(USD|INR)$"),
    db: Session = Depends(get_db)
):
    """
    Get Holdings Dashboard Summary (Point-in-time snapshot).
    """
    try:
        return holdings_dashboard_service.get_dashboard_summary(db, month, currency)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/details/{holding_id}", response_model=HoldingDetailsResponse)
def get_holding_details_endpoint(
    holding_id: int,
    currency: str = Query("USD", regex="^(USD|INR)$"),
    db: Session = Depends(get_db)
):
    """
    Get monthly historical details for a specific holding.
    """
    try:
        return holdings_dashboard_service.get_holding_details(db, holding_id, currency)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
