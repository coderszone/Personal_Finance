import argparse
import logging
import os
import re
from typing import Dict, List

import pandas as pd

from app.db import get_db_session
from app.services.transaction_type_loader import load_transaction_types_csv

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


def parse_accounts(s: str) -> List[str]:
    accounts = [a.strip() for a in s.split(",") if a.strip()]
    if not accounts:
        raise ValueError("No accounts provided. Example: --accounts 'A,B'")
    return accounts


def _canon_col(c: str) -> str:
    """
    Canonicalize a header so different variants map to the same key.
    Examples:
      "Sub Category" -> "subcategory"
      "SUB_CATEGORY" -> "subcategory"
      "ShortDescription" -> "shortdescription"
    """
    c = (c or "").strip().lower()
    c = re.sub(r"[\s\-_]+", "", c)  # remove spaces/underscores/dashes
    return c


def _upper_clean(s: str) -> str:
    """Strip, collapse whitespace, uppercase."""
    s = "" if s is None else str(s)
    s = " ".join(s.strip().split())
    return s.upper()


def _normalize_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, Dict[str, str]]:
    """
    Build a mapping from canonical column name -> actual column name in df.
    Returns (df_with_stripped_headers, canon_map)
    """
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]

    canon_map: Dict[str, str] = {}
    for col in df.columns:
        canon_map[_canon_col(col)] = col

    return df, canon_map


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Load transaction_type mappings from a master CSV for multiple accounts."
    )
    parser.add_argument(
        "--file",
        required=True,
        help="CSV file with columns: Description,Category,SubCategory,ShortDescription (any case accepted)",
    )
    parser.add_argument(
        "--accounts",
        required=True,
        help="Comma-separated account_name list (must exist in account table). "
             "Example: 'Chase_Checking_2869,Chase_CC_3309'",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be inserted without writing to DB.",
    )
    parser.add_argument(
        "--no-uppercase",
        action="store_true",
        help="Do NOT uppercase values before inserting (default is to uppercase).",
    )

    args = parser.parse_args()
    accounts = parse_accounts(args.accounts)

    print(f"Loading transaction types from: {args.file}")
    print(f"Target accounts: {', '.join(accounts)}")
    print(f"Dry run: {args.dry_run}")
    print("=" * 80)

    with get_db_session() as db:
        res = load_transaction_types_csv(
            db=db,
            csv_file=args.file,
            accounts=accounts,
            dry_run=args.dry_run,
            no_uppercase=args.no_uppercase,
        )
        
        # Print all logs from the service
        print("\nOperation Logs:")
        print("-" * 80)
        for line in res.get("logs", []):
            print(line)
        
        print("\n" + "=" * 80)
        
        if not res["success"]:
            print("❌ Load failed.")
            return

        if args.dry_run:
            print("✅ Dry run complete - no changes made to database")
        else:
            print("✅ Bulk load complete!")
            print(f"\nResults:")
            print(f"  Rows inserted: {res.get('rows_ok', 0)}")
            print(f"  Rows failed: {res.get('rows_failed', 0)}")
        
        print("=" * 80)


if __name__ == "__main__":
    main()
