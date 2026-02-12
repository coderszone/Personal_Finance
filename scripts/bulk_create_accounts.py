"""
Bulk create accounts from a CSV file.

Usage:
    python -m scripts.bulk_create_accounts --csv-file data/accounts_template.csv

CSV Format:
    account_name,account_number,bank_name,account_type,currency,active,location,open_date,close_date,notes
"""

from __future__ import annotations

import argparse
import csv
import sys
from datetime import datetime
from pathlib import Path

from app.db import get_db_session
from app.accounts import AccountsService


def parse_date(s: str | None):
    """Parse date string in YYYY-MM-DD format."""
    if not s or s.strip() == "":
        return None
    try:
        return datetime.strptime(s.strip(), "%Y-%m-%d").date()
    except ValueError as e:
        print(f"Warning: Invalid date format '{s}': {e}")
        return None


def parse_csv_value(value: str | None) -> str | None:
    """Parse CSV value, treating empty strings as None."""
    if value is None or value.strip() == "":
        return None
    return value.strip()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Bulk create accounts from a CSV file.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
CSV File Format:
  The CSV file should have the following columns (header row required):
  - account_name (required)
  - account_number (required)
  - bank_name (optional)
  - account_type (optional)
  - currency (optional, default: USD)
  - active (optional, default: ACTIVE)
  - location (optional)
  - open_date (optional, format: YYYY-MM-DD)
  - close_date (optional, format: YYYY-MM-DD)
  - notes (optional)

Example:
  python -m scripts.bulk_create_accounts --csv-file data/accounts.csv
  python -m scripts.bulk_create_accounts --csv-file data/accounts.csv --dry-run
        """
    )
    parser.add_argument(
        "--csv-file",
        required=True,
        help="Path to CSV file containing account data"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview accounts without creating them in the database"
    )

    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    if not csv_path.exists():
        print(f"Error: CSV file not found: {csv_path}")
        sys.exit(1)

    # Read and validate CSV
    accounts_data = []
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            # Validate required columns
            required_columns = {'account_name', 'account_number'}
            if not required_columns.issubset(reader.fieldnames or []):
                print(f"Error: CSV must contain columns: {required_columns}")
                print(f"Found columns: {reader.fieldnames}")
                sys.exit(1)
            
            for row_num, row in enumerate(reader, start=2):  # start=2 because row 1 is header
                # Validate required fields
                if not row.get('account_name') or not row.get('account_name').strip():
                    print(f"Warning: Row {row_num} missing account_name, skipping")
                    continue
                if not row.get('account_number') or not row.get('account_number').strip():
                    print(f"Warning: Row {row_num} missing account_number, skipping")
                    continue
                
                account_data = {
                    'account_name': row['account_name'].strip(),
                    'account_number': row['account_number'].strip(),
                    'bank_name': parse_csv_value(row.get('bank_name')),
                    'account_type': parse_csv_value(row.get('account_type')),
                    'currency': parse_csv_value(row.get('currency')) or 'USD',
                    'active': parse_csv_value(row.get('active')) or 'ACTIVE',
                    'location': parse_csv_value(row.get('location')),
                    'open_date': parse_date(row.get('open_date')),
                    'close_date': parse_date(row.get('close_date')),
                    'notes': parse_csv_value(row.get('notes')),
                }
                accounts_data.append(account_data)
    
    except Exception as e:
        print(f"Error reading CSV file: {e}")
        sys.exit(1)

    if not accounts_data:
        print("No valid account records found in CSV file.")
        sys.exit(1)

    print(f"\nFound {len(accounts_data)} account(s) to process")
    print("=" * 80)

    if args.dry_run:
        print("\n🔍 DRY RUN MODE - No changes will be made to the database\n")
        for i, data in enumerate(accounts_data, start=1):
            print(f"\nAccount {i}:")
            print(f"  account_name   : {data['account_name']}")
            print(f"  account_number : {data['account_number']}")
            print(f"  bank_name      : {data['bank_name']}")
            print(f"  account_type   : {data['account_type']}")
            print(f"  currency       : {data['currency']}")
            print(f"  active         : {data['active']}")
            print(f"  location       : {data['location']}")
            print(f"  open_date      : {data['open_date']}")
            print(f"  close_date     : {data['close_date']}")
            print(f"  notes          : {data['notes']}")
        print("\n" + "=" * 80)
        print(f"✅ Dry run complete. {len(accounts_data)} account(s) would be created.")
        return

    # Create accounts in database
    created_count = 0
    failed_count = 0
    
    with get_db_session() as db:
        svc = AccountsService(db)
        
        for i, data in enumerate(accounts_data, start=1):
            try:
                acct = svc.create_account(**data)
                created_count += 1
                
                print(f"\n✅ Created account {i}/{len(accounts_data)}:")
                print(f"  account_id     : {acct.account_id}")
                print(f"  account_name   : {acct.account_name}")
                print(f"  account_number : {acct.account_number}")
                print(f"  bank_name      : {acct.bank_name}")
                print(f"  account_type   : {acct.account_type}")
                print(f"  currency       : {acct.currency}")
                print(f"  active         : {acct.active}")
                
            except Exception as e:
                failed_count += 1
                print(f"\n❌ Failed to create account {i}/{len(accounts_data)}:")
                print(f"  account_name   : {data['account_name']}")
                print(f"  Error          : {e}")

    print("\n" + "=" * 80)
    print(f"✅ Successfully created: {created_count} account(s)")
    if failed_count > 0:
        print(f"❌ Failed: {failed_count} account(s)")
    print("=" * 80)


if __name__ == "__main__":
    main()
