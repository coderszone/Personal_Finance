import logging
import re
from datetime import date, datetime
from typing import Dict, List, Any, Optional

import pandas as pd
from sqlalchemy import text, select
from sqlalchemy.orm import Session

from app.models import AcctTDCRMOverrideMapConfig, Account

logger = logging.getLogger(__name__)

def _canon_col(c: str) -> str:
    c = (c or "").strip().lower()
    c = re.sub(r"[\s\-_]+", "", c)
    return c

def _upper_clean(s: Any) -> str:
    s = "" if s is None else str(s)
    s = " ".join(s.strip().split())
    return s.upper()

def _parse_date(val: Any) -> Optional[date]:
    if pd.isna(val) or val == "":
        return None
    s = str(val).strip()
    try:
        # Try common formats
        for fmt in ["%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y", "%Y%m%d"]:
            try:
                return datetime.strptime(s, fmt).date()
            except ValueError:
                continue
        # Fallback to pandas
        dt = pd.to_datetime(s, errors='coerce')
        if not pd.isna(dt):
            return dt.date()
    except Exception:
        pass
    return None

def _normalize_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, Dict[str, str]]:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    canon_map: Dict[str, str] = {}
    for col in df.columns:
        canon_map[_canon_col(col)] = col
    return df, canon_map

def load_transaction_type_overrides_csv(
    db: Session,
    csv_file: Any,
    accounts: List[str],
    dry_run: bool = False,
    no_uppercase: bool = False,
) -> Dict[str, Any]:
    """
    Loads transaction type overrides from a CSV file.
    Only creates/updates, does not delete.
    Matches primarily on (Account, Date, Description).
    """
    logs = []
    
    def log(msg):
        logger.info(msg)
        logs.append(msg)
    
    def log_error(msg):
        logger.error(msg)
        logs.append(f"ERROR: {msg}")

    try:
        df = pd.read_csv(csv_file, dtype=str).fillna("")
    except Exception as e:
        log_error(f"Failed to read CSV: {e}")
        return {"success": False, "logs": logs}

    df, cmap = _normalize_columns(df)

    # Required columns: Date, Description, Category
    required = {"date", "description", "category"} 
    # Mappings for variants
    # Date variants: date, transactiondate, txndate
    # Description variants: description, desc
    # Category: category
    
    col_date = cmap.get("date") or cmap.get("transactiondate") or cmap.get("txndate")
    col_desc = cmap.get("description") or cmap.get("desc")
    col_cat = cmap.get("category")
    col_sub = cmap.get("subcategory")
    col_role = cmap.get("role")
    col_subrole = cmap.get("subrole")
    col_shortdesc = cmap.get("shortdesc") or cmap.get("shortdescription")
    col_notes = cmap.get("notes")
    
    missing = []
    if not col_date: missing.append("Date")
    if not col_desc: missing.append("Description")
    if not col_cat: missing.append("Category")
    
    if missing:
        log_error(f"Missing required columns in CSV: {missing}. Found: {list(df.columns)}")
        return {"success": False, "logs": logs}

    total_rows = len(df)
    log(f"Loaded {total_rows} rows from CSV; applying to {len(accounts)} accounts: {accounts}")

    to_upper = not no_uppercase
    expanded = []

    for idx, r in df.iterrows():
        raw_date = r[col_date]
        d = _parse_date(raw_date)
        if not d:
            log(f"Skipping row {idx+1}: invalid date '{raw_date}'")
            continue
        
        desc = r[col_desc]
        cat = r[col_cat]
        sub = r[col_sub] if col_sub else None
        role = r[col_role] if col_role else None
        subrole = r[col_subrole] if col_subrole else None
        shortdesc = r[col_shortdesc] if col_shortdesc else None
        notes = r[col_notes] if col_notes else "bulk-load"

        if to_upper:
            desc = _upper_clean(desc)
            cat = _upper_clean(cat)
            sub = _upper_clean(sub)
            role = _upper_clean(role)
            subrole = _upper_clean(subrole)
            # shortdesc usually mixed case? Only normalize spaces?
            shortdesc = " ".join(str(shortdesc).strip().split()) if shortdesc else None
        else:
            desc = " ".join(str(desc).strip().split())
            cat = " ".join(str(cat).strip().split())
            sub = " ".join(str(sub).strip().split()) if sub else None
            role = " ".join(str(role).strip().split()) if role else None
            subrole = " ".join(str(subrole).strip().split()) if subrole else None
            shortdesc = " ".join(str(shortdesc).strip().split()) if shortdesc else None

        for acct in accounts:
            # Resolve account ID inside loop or pre-calculate map outside
            # Given we have db session...
            acct_id = db.execute(select(Account.account_id).where(Account.account_name == acct)).scalar_one_or_none()
            if not acct_id:
                log_error(f"Account not found: {acct}")
                continue
            
            expanded.append({
                "account_name": acct,
                "account_id": acct_id,
                "transaction_date": d,
                "description": desc,
                "category": cat,
                "subcategory": sub,
                "role": role,
                "sub_role": subrole,
                "short_description": shortdesc,
                "notes": notes,
            })

    if dry_run:
        log(f"DRY RUN: would insert/update {len(expanded)} rows")
        return {"success": True, "logs": logs, "dry_run": True}

    rows_ok = 0
    rows_failed = 0

    for i, row in enumerate(expanded, start=1):
        try:
            # Upsert logic: Check if exists
            # Upsert logic: Check if exists
            stmt = select(AcctTDCRMOverrideMapConfig).where(
                AcctTDCRMOverrideMapConfig.account_id == row["account_id"],
                AcctTDCRMOverrideMapConfig.transaction_date == row["transaction_date"],
                AcctTDCRMOverrideMapConfig.description == row["description"],
            )
            obj = db.execute(stmt).scalar_one_or_none()
            if obj:
                # Update
                obj.category = row["category"]
                obj.subcategory = row["subcategory"]
                obj.role = row["role"]
                obj.sub_role = row["sub_role"]
                obj.short_description = row["short_description"]
                obj.notes = row["notes"]
            else:
                # Insert
                obj = AcctTDCRMOverrideMapConfig(
                    account_id=row["account_id"],
                    transaction_date=row["transaction_date"],
                    description=row["description"],
                    category=row["category"],
                    subcategory=row["subcategory"],
                    role=row["role"],
                    sub_role=row["sub_role"],
                    short_description=row["short_description"],
                    notes=row["notes"],
                )
                db.add(obj)
            
            # Flush periodically
            if i % 100 == 0:
                db.flush()
            
            rows_ok += 1
        except Exception as e:
            rows_failed += 1
            log_error(f"Failed at row {i}: {e}")

    try:
        db.commit()
        log(f"Committed {rows_ok} updates.")
    except Exception as e:
        db.rollback()
        log_error(f"Commit failed: {e}")
        return {"success": False, "logs": logs}

    return {
        "success": True,
        "logs": logs,
        "rows_ok": rows_ok,
        "rows_failed": rows_failed,
    }
