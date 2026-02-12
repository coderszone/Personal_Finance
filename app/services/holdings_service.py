from __future__ import annotations

import io
import pandas as pd
from typing import BinaryIO, Optional, Union
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from datetime import datetime

from app.models import (
    Holding, 
    HoldingsTypeConfig, 
    HoldingsClassConfig, 
    Account
)
from app.api.schemas.holdings import UploadResult

def _normalize(val):
    if pd.isna(val) or val is None:
        return None
    return str(val).strip().upper()

def _parse_date(val):
    if pd.isna(val) or val is None or val == "":
        return None
    try:
        # Pandas to_datetime is very flexible
        dt = pd.to_datetime(val)
        return dt.date()
    except:
        return None

def process_holdings_upload(
    db: Session,
    file_obj: BinaryIO,
    filename: str,
    dry_run: bool = False
) -> UploadResult:
    # 1. Load Data
    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(file_obj)
        else:
            df = pd.read_excel(file_obj)
    except Exception as e:
        raise ValueError(f"Failed to parse file: {e}")

    # Standardize headers
    df.columns = [c.lower().strip() for c in df.columns]
    
    # Required columns check
    required = ['holdings_name', 'type', 'class']
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    # 2. Pre-fetch Lookups to minimize DB hits
    types_map = {
        r.holdings_type_name.upper(): r.holdings_type_config_id 
        for r in db.execute(select(HoldingsTypeConfig)).scalars().all()
    }
    classes_map = {
        r.holdings_class_name.upper(): r.holdings_class_config_id 
        for r in db.execute(select(HoldingsClassConfig)).scalars().all()
    }
    accounts_map = {
        r.account_name.upper(): r.account_id 
        for r in db.execute(select(Account)).scalars().all()
    }
    # Existing holdings for associated_with OR duplicate check
    # We'll query duplicate check row-by-row or fetch all names? 
    # Fetching all names is safer for small-medium datasets.
    existing_holdings = db.execute(select(Holding.holdings_name, Holding.holdings_id)).all()
    existing_name_id_map = {row.holdings_name.upper(): row.holdings_id for row in existing_holdings}

    inserted = 0
    skipped = 0
    errors = []

    # 3. Iterate
    for idx, row in df.iterrows():
        row_num = idx + 2 # 1-based + header
        
        try:
            h_name = _normalize(row.get('holdings_name'))
            if not h_name:
                continue # Skip empty rows

            # Check duplication
            if h_name in existing_name_id_map:
                skipped += 1
                continue

            # Resolve FKs
            t_name = _normalize(row.get('type'))
            c_name = _normalize(row.get('class'))
            
            if not t_name or t_name not in types_map:
                errors.append({"row_number": row_num, "message": f"Type '{t_name}' not found"})
                continue
            
            if not c_name or c_name not in classes_map:
                errors.append({"row_number": row_num, "message": f"Class '{c_name}' not found"})
                continue
                
            acct_name = _normalize(row.get('account_name'))
            acct_id = accounts_map.get(acct_name) if acct_name else None
            if acct_name and not acct_id:
                # User said "blank allowed", but if provided and invalid? "raise a meaningful error"
                errors.append({"row_number": row_num, "message": f"Account '{acct_name}' not found"})
                continue

            assoc_name = _normalize(row.get('associated_with'))
            assoc_id = None
            if assoc_name:
                # Must reference EXISTING holding (either in DB before upload, or newly inserted?)
                # Requirement: "associated_with references holdings_name of another row"
                # If it references a row in THIS file that hasn't been inserted yet, we have a problem.
                # Simplest approach: Only link to ALREADY inserted (DB or previous rows in this batch).
                # better: Update existing_name_id_map as we insert.
                if assoc_name in existing_name_id_map:
                    assoc_id = existing_name_id_map[assoc_name]
                else:
                    errors.append({"row_number": row_num, "message": f"Associated Holding '{assoc_name}' not found (must exist or be earlier in file)."})
                    continue

            # Construct Object
            obj = Holding(
                holdings_name=h_name, # Normalized? User request: "Normalize text fields to uppercase" -> Yes.
                holdings_type_config_id=types_map[t_name],
                holdings_class_config_id=classes_map[c_name],
                account_id=acct_id,
                holdings_associated_with=assoc_id,
                description=row.get('description'),
                start_date=_parse_date(row.get('start_date')),
                location=row.get('location'),
                fully_paid=_normalize(row.get('fully_paid')),
                expected_closure_date=_parse_date(row.get('expected_closure_date')),
                actual_closure_date=_parse_date(row.get('actual_closure_date')),
                is_active=_normalize(row.get('is_active')) or 'Y',
                notes=None 
            )
            
            db.add(obj)
            db.flush() # Get ID
            
            existing_name_id_map[h_name] = obj.holdings_id
            inserted += 1

        except Exception as e:
            errors.append({"row_number": row_num, "message": str(e)})

    if not dry_run:
        db.commit()
    else:
        db.rollback()

    return UploadResult(
        rows_in_file=len(df),
        inserted_count=inserted,
        skipped_existing_count=skipped,
        errors=errors
    )
