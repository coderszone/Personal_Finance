#!/usr/bin/env python3
"""
Load Transaction Type Overrides from CSV

This script loads override rules into the acct_tdcrm_override_map_config table.
Overrides are used to force specific transactions to be classified in a certain way,
bypassing the normal classification rules.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db import get_db_session
from app.services.transaction_type_override_loader import load_transaction_type_overrides_csv

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Load transaction type overrides from CSV into acct_tdcrm_override_map_config table."
    )
    parser.add_argument(
        "--file",
        required=True,
        help="Path to CSV file with override data"
    )
    parser.add_argument(
        "--accounts",
        required=True,
        help="Comma-separated list of account names to apply overrides to (e.g., 'Chase_Checking_2869,Chase_CC_3309')"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview changes without committing to database"
    )
    parser.add_argument(
        "--no-uppercase",
        action="store_true",
        help="Don't convert description/category to uppercase (keep original case)"
    )

    args = parser.parse_args()

    csv_path = args.file
    if not Path(csv_path).exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    # Parse accounts
    accounts = [a.strip() for a in args.accounts.split(",") if a.strip()]
    if not accounts:
        raise ValueError("No accounts provided")

    print("=" * 80)
    print("TRANSACTION TYPE OVERRIDE LOADER")
    print("=" * 80)
    print(f"CSV File      : {csv_path}")
    print(f"Accounts      : {', '.join(accounts)}")
    print(f"Dry Run       : {args.dry_run}")
    print(f"No Uppercase  : {args.no_uppercase}")
    print("=" * 80)
    print()

    with get_db_session() as db:
        result = load_transaction_type_overrides_csv(
            db=db,
            csv_file=csv_path,
            accounts=accounts,
            dry_run=args.dry_run,
            no_uppercase=args.no_uppercase,
        )

    print()
    print("=" * 80)
    print("RESULTS")
    print("=" * 80)
    
    # Print all logs
    for log_line in result.get("logs", []):
        print(log_line)
    
    print()
    print("-" * 80)
    
    if result.get("success"):
        if result.get("dry_run"):
            print("✅ DRY RUN SUCCESSFUL")
        else:
            print("✅ LOAD SUCCESSFUL")
            print(f"   Rows Loaded : {result.get('rows_ok', 0)}")
            print(f"   Rows Failed : {result.get('rows_failed', 0)}")
    else:
        print("❌ LOAD FAILED")
        sys.exit(1)
    
    print("=" * 80)


if __name__ == "__main__":
    main()
