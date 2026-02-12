from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.services.dashboard_service import get_net_worth_data, get_transaction_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

@router.get("/networth")
def get_net_worth(
    from_period: str = Query(..., description="Start Period (YYYY-MM)"),
    to_period: str = Query(..., description="End Period (YYYY-MM)"),
    currency: str = Query("USD", description="Currency (USD or INR)"),
    db: Session = Depends(get_db)
):
    try:
        return get_net_worth_data(db, from_period, to_period, currency)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/summary")
def get_dashboard_summary(
    start_date: str = Query(..., description="Start Date (YYYY-MM-DD)"),
    end_date: str = Query(..., description="End Date (YYYY-MM-DD)"),
    currency_mode: str = Query("USD", description="Currency Mode (USD/INR)"),
    sort_order: str = Query("desc", description="Sort Order (asc/desc)"),
    account_names: Optional[str] = Query(None, description="Comma separated account names"),
    db: Session = Depends(get_db)
):
    try:
        accts = None
        if account_names:
            accts = [a.strip() for a in account_names.split(",") if a.strip()]
            
        return get_transaction_dashboard_summary(
            db, 
            start_date, 
            end_date, 
            currency_mode, 
            accts, 
            sort_order
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
