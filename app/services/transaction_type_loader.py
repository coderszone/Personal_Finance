import io
import logging
import re
from typing import Dict, List, Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.transaction_types import TransactionTypesService

logger = logging.getLogger(__name__)

def _canon_col(c: str) -> str:
    c = (c or "").strip().lower()
    c = re.sub(r"[\s\-_]+", "", c)
    return c

def _upper_clean(s: Any) -> str:
    s = "" if s is None else str(s)
    s = " ".join(s.strip().split())
    return s.upper()

def _normalize_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, Dict[str, str]]:
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    canon_map: Dict[str, str] = {}
    for col in df.columns:
        canon_map[_canon_col(col)] = col
    return df, canon_map

def load_transaction_types_csv(
    db: Session,
    csv_file: Any,  # file path or file-like object
    accounts: List[str],
    dry_run: bool = False,
    no_uppercase: bool = False,
) -> Dict[str, Any]:
    """
    Loads transaction types from a CSV file for specified accounts.
    Returns a summary dictionary.
    """
    logs = []
    
    # Custom logger to capture output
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

    required = {"description", "category", "subcategory", "shortdescription"}
    missing = [k for k in required if k not in cmap]
    if missing:
        log_error(f"Missing required columns in CSV: {missing}. Found: {list(df.columns)}")
        return {"success": False, "logs": logs}

    col_desc = cmap["description"]
    col_cat = cmap["category"]
    col_sub = cmap["subcategory"]
    col_short = cmap["shortdescription"]

    total_rows = len(df)
    log(f"Loaded {total_rows} rows from CSV; applying to {len(accounts)} accounts: {accounts}")

    to_upper = not no_uppercase
    expanded = []

    for idx, r in df.iterrows():
        desc = r[col_desc]
        cat = r[col_cat]
        sub = r[col_sub]
        short_desc = r[col_short]

        if to_upper:
            desc = _upper_clean(desc)
            cat = _upper_clean(cat)
            sub = _upper_clean(sub)
            short_desc = _upper_clean(short_desc)
        else:
            desc = " ".join(str(desc).strip().split())
            cat = " ".join(str(cat).strip().split())
            sub = " ".join(str(sub).strip().split())
            short_desc = " ".join(str(short_desc).strip().split())

        if not short_desc:
            log(f"Skipping row {idx+1} with empty ShortDescription")
            continue

        for acct in accounts:
            expanded.append({
                "account_name": acct,
                "short_description": short_desc,
                "category": cat or None,
                "subcategory": sub or None,
                "description": desc or None,
                "notes": "bulk-load",
            })

    if dry_run:
        log(f"DRY RUN: would insert {len(expanded)} rows")
        return {"success": True, "logs": logs, "dry_run": True}

    rows_ok = 0
    rows_failed = 0
    svc = TransactionTypesService(db)

    for i, row in enumerate(expanded, start=1):
        try:
            svc.create_transaction_type(
                account_name=row["account_name"],
                short_description=row["short_description"],
                category=row["category"],
                subcategory=row["subcategory"],
                description=row["description"],
                notes=row["notes"],
            )
            rows_ok += 1
            if rows_ok % 50 == 0:
                log(f"Inserted {rows_ok} rows so far...")
        except Exception as e:
            rows_failed += 1
            log_error(f"Insert failed at row {i} ({row.get('description')}): {e}")

    # Sync Role/SubRole
    log("Syncing Role/SubRole from CategoryMapping...")
    stmt = text("""
        UPDATE acct_tran_desc_category_role_map_config tt
        SET role = cm.role, sub_role = cm.sub_role
        FROM category_mapping_config cm
        WHERE tt.category = cm.category AND tt.subcategory = cm.subcategory
        AND cm.active = 'Y'
        AND (tt.role IS DISTINCT FROM cm.role OR tt.sub_role IS DISTINCT FROM cm.sub_role)
    """)
    result = db.execute(stmt)
    db.commit()
    log(f"Updated {result.rowcount} rows with role info.")
    
    log("Bulk load complete.")
    log(f"Inserted: {rows_ok}, Failed: {rows_failed}")
    
    return {
        "success": True,
        "logs": logs,
        "rows_ok": rows_ok,
        "rows_failed": rows_failed,
    }
