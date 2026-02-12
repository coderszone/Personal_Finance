import logging
import pandas as pd
from pathlib import Path
from sqlalchemy.orm import Session
from typing import Any, Dict, List

from app.category_mappings import CategoryMappingsService

logger = logging.getLogger(__name__)

def _clean_upper(s: Any) -> str:
    """
    Strip, collapse multiple spaces, and uppercase.
    Returns "" for None/blank.
    """
    if s is None:
        return ""
    val = str(s).strip()
    val = " ".join(val.split())
    return val.upper()

def load_category_mapping_csv(
    db: Session,
    csv_source: Any, # path string or file-like object
    dry_run: bool = False
) -> Dict[str, Any]:
    """
    Loads (CATEGORY, SUBCATEGORY) pairs from a CSV into category_mapping table.
    
    Returns a dictionary with stats and logs.
    """
    logs = []
    def log(msg):
        logger.info(msg)
        logs.append(msg)
    
    def log_error(msg):
        logger.error(msg)
        logs.append(f"ERROR: {msg}")

    try:
        # csv_source can be a path or a file-like object (StringIO/BytesIO)
        df = pd.read_csv(csv_source, dtype=str).fillna("")
    except Exception as e:
        log_error(f"Failed to read CSV: {e}")
        return {"success": False, "logs": logs}

    # Normalize column names
    normalized_cols = {}
    for c in df.columns:
        canon = str(c).strip().upper()
        canon = canon.replace(" ", "").replace("_", "").replace("-", "")
        normalized_cols[c] = canon

    df = df.rename(columns=normalized_cols)

    required_cols = {"CATEGORY", "SUBCATEGORY"}
    missing = required_cols - set(df.columns)
    if missing:
        log_error(f"Missing required columns in CSV: {sorted(missing)}. Found: {list(df.columns)}")
        return {"success": False, "logs": logs}

    rows = []
    for _, r in df.iterrows():
        cat = _clean_upper(r.get("CATEGORY", ""))
        sub = _clean_upper(r.get("SUBCATEGORY", ""))
        role = _clean_upper(r.get("ROLE", ""))
        sub_role = _clean_upper(r.get("SUBROLE", ""))

        if not cat or not sub:
            continue

        rows.append((cat, sub, role, sub_role))

    # De-dup within file
    rows = sorted(set(rows))
    
    log(f"Found {len(rows)} unique valid pairs in CSV")

    inserted = 0
    skipped_existing = 0
    failed = 0

    svc = CategoryMappingsService(db)

    for cat, sub, role, sub_role in rows:
        if dry_run:
            log(f"[DRY RUN] Would insert: ({cat}, {sub}, {role}, {sub_role})")
            continue

        # Check if already exists (active or inactive)
        if svc.exists_pair(category=cat, subcategory=sub, active_only=False):
            skipped_existing += 1
            continue

        try:
            svc.create_category_mapping(
                category=cat,
                subcategory=sub,
                role=role or None,
                sub_role=sub_role or None,
                active="Y",
                notes="Loaded from CSV",
            )
            inserted += 1
        except Exception as e:
            failed += 1
            log_error(f"Failed inserting ({cat}, {sub}): {e}")

    summary = {
        "success": True,
        "logs": logs,
        "unique_valid_pairs": len(rows),
        "inserted": inserted,
        "skipped_existing": skipped_existing,
        "failed": failed,
        "dry_run": dry_run,
    }
    
    log(f"Load complete. Inserted: {inserted}, Skipped: {skipped_existing}, Failed: {failed}")
    return summary
