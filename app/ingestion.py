# app/ingestion.py
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from datetime import datetime, date
from decimal import Decimal
from pathlib import Path
from typing import Any, Optional

import pandas as pd
import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Account, Staging

logger = logging.getLogger(__name__)

# If you haven't configured logging yet, this prevents "No handler" warnings and
# still lets logs show up in many environments.
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


def generate_batch_id() -> int:
    """
    Returns BIGINT batch id in format: YYYYMMDDHH24MISSmmm (milliseconds).
    Example: 20260124153045123
    """
    now = datetime.now()
    batch_str = now.strftime("%Y%m%d%H%M%S") + f"{int(now.microsecond / 1000):03d}"
    return int(batch_str)


def _load_yaml_config(format_id: str) -> dict[str, Any]:
    """
    Loads statement format YAML from STATEMENT_FORMAT_DIR (env) or default path.
    """
    base_dir = os.getenv("STATEMENT_FORMAT_DIR", "./config/statement_formats")
    cfg_path = Path(base_dir) / f"{format_id}.yaml"
    if not cfg_path.exists():
        raise FileNotFoundError(f"Statement format config not found: {cfg_path}")

    with cfg_path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def _assert_account_exists(db: Session, account_name: str) -> None:
    """
    Guard: Ensure the provided account_name exists in the account table.

    Why:
      - transaction_entries has FK dependency on account_name
      - staging.account should match account.account_name for consistency
    """
    stmt = select(Account.account_name).where(Account.account_name == account_name)
    exists = db.execute(stmt).scalar()
    if not exists:
        raise ValueError(
            f"Account '{account_name}' does not exist in table 'account'. "
            f"Create it first before loading statements."
        )


def _get_account_currency(db: Session, account_name: str) -> Optional[str]:
    """
    Returns the currency configured on the account table (if set).
    """
    stmt = select(Account.currency).where(Account.account_name == account_name)
    return db.execute(stmt).scalar()


def _parse_date(val: Any, date_cfg: dict[str, Any]) -> Optional[date]:
    """
    Parse date strings using either a single configured format or a list of formats.
    Returns None if value is blank/NaN/unparseable (if fallback returns NaT).
    """
    if val is None:
        return None
    s = str(val).strip()
    if s == "" or s.lower() == "nan":
        return None

    fmt = date_cfg.get("format")
    if fmt:
        return datetime.strptime(s, fmt).date()

    fmts = date_cfg.get("formats")
    if fmts:
        for f in fmts:
            try:
                return datetime.strptime(s, f).date()
            except ValueError:
                continue
        raise ValueError(f"Unable to parse date '{s}' with formats={fmts}")

    # Fallback (less strict)
    dt = pd.to_datetime(s, errors="coerce")
    if pd.isna(dt):
        return None
    return dt.date()


def _parse_number(val: Any, num_cfg: dict[str, Any]) -> Optional[Decimal]:
    """
    Parse amount fields, handling:
      - currency symbols
      - thousands separators
      - parentheses negatives
      - custom decimal separators
    """
    if val is None:
        return None
    s = str(val).strip()
    if s == "" or s.lower() == "nan":
        return None

    # Remove currency symbols (if configured)
    for sym in num_cfg.get("currency_symbols", []):
        s = s.replace(sym, "")

    if num_cfg.get("strip_whitespace", True):
        s = s.strip()

    # Parentheses negative: (123.45) -> -123.45
    neg = False
    if num_cfg.get("parentheses_negative", True) and s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1].strip()

    thousands = num_cfg.get("thousands_sep", ",")
    dec = num_cfg.get("decimal_sep", ".")

    if thousands:
        s = s.replace(thousands, "")
    if dec and dec != ".":
        s = s.replace(dec, ".")

    # Handle leading '+'
    if num_cfg.get("plus_sign_positive", True) and s.startswith("+"):
        s = s[1:].strip()

    if not s:
        return None

    try:
        d = Decimal(s)
    except Exception as e:
        raise ValueError(f"Failed to parse number '{val}' (cleaned: '{s}'): {e}")

    return -abs(d) if neg else d


def _normalize_colnames(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize column names by stripping whitespace.
    """
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    return df


@dataclass
class IngestionResult:
    batch_id: int
    rows_read: int
    rows_inserted: int
    file_name: str


def load_csv_to_staging(
    db: Session,
    *,
    format_id: str,
    csv_path: str,
    account_name: str,
    currency_override: Optional[str] = None,
    batch_id: Optional[int] = None,
) -> IngestionResult:
    """
    Loads a CSV file into staging based on YAML mapping.

    Behavior:
      - Validates account exists (guard)
      - Inserts processed_status = 'Pending'
      - Uses batch_id in YYYYMMDDHH24MISSmmm format (BIGINT)
      - Loads description (required)
      - Loads balance (optional)
      - prediction_percentage defaults to NULL
    """
    logger.info(
        "Starting ingestion: format_id=%s, csv_path=%s, account_name=%s",
        format_id,
        csv_path,
        account_name,
    )

    # Guard: account must exist
    _assert_account_exists(db, account_name)

    cfg = _load_yaml_config(format_id)

    fcfg = cfg.get("file", {})
    file_type = fcfg.get("type", "csv").lower()
    delimiter = fcfg.get("delimiter", ",")
    encoding = fcfg.get("encoding", "utf-8")
    header_row = fcfg.get("header_row", 0)

    if file_type in ["excel", "xls", "xlsx"]:
        # Excel ingestion
        # header_row is 0-indexed in pandas read_excel too
        df = pd.read_excel(
            csv_path,
            header=header_row,
            dtype=str,
        )
    else:
        # CSV ingestion (default)
        df = pd.read_csv(
            csv_path,
            delimiter=delimiter,
            encoding=encoding,
            header=header_row,
            dtype=str,
            index_col=False,
        )

    # Remove Excel artifact columns (e.g., "Unnamed: 0")
    df = df.loc[:, ~df.columns.str.match(r"^Unnamed")]

    # Normalize column headers (trim spaces)
    df = _normalize_colnames(df)

    cols = cfg.get("columns", {}) or {}

    # Required for new staging schema
    desc_col = cols.get("description")

    # Optional new staging schema
    balance_col = cols.get("balance")

    parsing = cfg.get("parsing", {}) or {}
    date_cfg = parsing.get("date", {}) or {}
    num_cfg = parsing.get("number", {}) or {}

    # Currency resolution
    default_currency = (cfg.get("currency", {}) or {}).get("default", None)
    acct_currency = _get_account_currency(db, account_name)

    currency = (
        currency_override
        or (acct_currency.strip() if isinstance(acct_currency, str) and acct_currency.strip() else None)
        or default_currency
        or os.getenv("DEFAULT_CURRENCY", "USD")
    )

    logger.info(
        "Currency resolved: override=%s account=%s yaml_default=%s final=%s",
        currency_override,
        acct_currency,
        default_currency,
        currency,
    )

    # Determine mappings
    date_col = cols.get("date") or cols.get("txn_date") or cols.get("transaction_date")
    amount_col = cols.get("amount")

    # For direction/type/credit-debit logic
    direction_col = cols.get("direction") or cols.get("credit_debit")
    type_col = cols.get("type") or cols.get("txn_type")
    credit_col = cols.get("credit")
    debit_col = cols.get("debit")

    # Validate required mapped columns exist
    if not date_col or date_col not in df.columns:
        raise ValueError(f"Config '{format_id}' missing date column mapping or column not found: {date_col}")

    if not desc_col or desc_col not in df.columns:
        raise ValueError(
            f"Config '{format_id}' missing description column mapping or column not found: {desc_col}"
        )

    # Amount parsing mode
    amount_logic = cfg.get("amount_logic", {}) or {}
    mode = amount_logic.get("mode", "signed_amount")

    # Batch id: shared for every record inserted for this file
    batch_id_val = batch_id if batch_id is not None else generate_batch_id()
    file_name = Path(csv_path).name

    # Optional row rules
    row_rules = cfg.get("row_rules", {}) or {}
    skip_patterns = row_rules.get("skip_if_description_matches", []) or []

    def should_skip_row(r: pd.Series) -> bool:
        # Skip empty lines
        if row_rules.get("skip_if_all_null", True):
            if all((v is None or str(v).strip() == "" or str(v).strip().lower() == "nan") for v in r.values):
                return True

        # Skip header/footer-like lines by description pattern
        if desc_col and desc_col in df.columns and skip_patterns:
            desc = str(r.get(desc_col, "") or "")
            for pat in skip_patterns:
                if pd.Series([desc]).str.match(pat).iloc[0]:
                    return True

        return False

    staging_rows: list[Staging] = []
    skipped = 0

    for _, row in df.iterrows():
        if should_skip_row(row):
            skipped += 1
            continue

        # Required fields
        txn_date = _parse_date(row.get(date_col), date_cfg)
        desc_val = str(row.get(desc_col) or "").strip()

        # Optional balance
        bal_val: Optional[Decimal] = None
        if balance_col and balance_col in df.columns:
            bal_val = _parse_number(row.get(balance_col), num_cfg)

        amount: Optional[Decimal] = None
        credit_debit: Optional[str] = None

        # Amount derivation rules based on configured mode
        if mode == "direction_column":
            if not direction_col or direction_col not in df.columns:
                raise ValueError(
                    f"direction_column mode requires 'columns.direction' present in file. Missing: {direction_col}"
                )

            raw_dir = (row.get(direction_col) or "").strip().upper()
            credit_vals = {v.strip().upper() for v in (amount_logic.get("credit_values") or ["CREDIT"])}
            debit_vals = {v.strip().upper() for v in (amount_logic.get("debit_values") or ["DEBIT"])}

            raw_amt = _parse_number(row.get(amount_col), num_cfg) if amount_col else None
            if raw_amt is not None:
                raw_amt = abs(raw_amt) if amount_logic.get("apply_abs_before_sign", True) else raw_amt

                if raw_dir in credit_vals:
                    amount = +raw_amt
                    credit_debit = "CREDIT"
                elif raw_dir in debit_vals:
                    amount = -raw_amt
                    credit_debit = "DEBIT"
                else:
                    # Unknown direction value
                    amount = raw_amt
                    credit_debit = raw_dir or None

        elif mode == "type_column":
            if not type_col or type_col not in df.columns:
                raise ValueError(f"type_column mode requires 'columns.type' present in file. Missing: {type_col}")

            raw_type = (row.get(type_col) or "").strip().upper()
            pos_vals = {v.strip().upper() for v in (amount_logic.get("positive_values") or ["RETURN"])}
            neg_vals = {v.strip().upper() for v in (amount_logic.get("negative_values") or ["SALE"])}

            raw_amt = _parse_number(row.get(amount_col), num_cfg) if amount_col else None
            if raw_amt is not None:
                raw_amt = abs(raw_amt) if amount_logic.get("apply_abs_before_sign", True) else raw_amt

                if raw_type in pos_vals:
                    amount = +raw_amt
                    credit_debit = "CREDIT"
                elif raw_type in neg_vals:
                    amount = -raw_amt
                    credit_debit = "DEBIT"
                else:
                    # fallback: trust sign in amount if configured
                    fb = amount_logic.get("fallback", "signed_amount")
                    if fb == "signed_amount":
                        signed_amt = _parse_number(row.get(amount_col), num_cfg)
                        amount = signed_amt
                        credit_debit = "CREDIT" if (signed_amt is not None and signed_amt >= 0) else "DEBIT"

        elif mode == "credit_debit":
            if not credit_col or not debit_col:
                raise ValueError("credit_debit mode requires columns.credit and columns.debit")

            c = _parse_number(row.get(credit_col), num_cfg) or Decimal("0")
            d = _parse_number(row.get(debit_col), num_cfg) or Decimal("0")

            amount = c - d
            credit_debit = "CREDIT" if amount >= 0 else "DEBIT"

        else:  # signed_amount
            if not amount_col or amount_col not in df.columns:
                raise ValueError(f"signed_amount mode requires 'columns.amount' present in file. Missing: {amount_col}")
            amount = _parse_number(row.get(amount_col), num_cfg)
            credit_debit = "CREDIT" if (amount is not None and amount >= 0) else "DEBIT"

        staging_rows.append(
            Staging(
                batch_id=batch_id_val,
                file_name=file_name,
                account_name=account_name,
                currency=currency,
                transaction_date=txn_date,
                credit_debit=credit_debit,
                description=(desc_val[:255] if desc_val else None),
                transaction_amount=amount,
                balance=bal_val,
                processed_status="PENDING",
                prediction_percentage=None,  # placeholder for later
            )
        )

    if staging_rows:
        db.add_all(staging_rows)
        db.commit()
        logger.info(
            "Inserted staging rows: batch_id=%s, inserted=%d, read=%d, skipped=%d",
            batch_id_val,
            len(staging_rows),
            len(df),
            skipped,
        )
    else:
        logger.warning(
            "No rows inserted: batch_id=%s, read=%d, skipped=%d (check file/config filters)",
            batch_id_val,
            len(df),
            skipped,
        )

    return IngestionResult(
        batch_id=batch_id_val,
        rows_read=int(len(df)),
        rows_inserted=int(len(staging_rows)),
        file_name=file_name,
    )
