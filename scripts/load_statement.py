# scripts/load_statement.py
from __future__ import annotations

import argparse
import os
import shutil
from pathlib import Path

from app.db import get_db_session
from app.ingestion import load_csv_to_staging


def archive_file(src_path: str, batch_id: int) -> str:
    processed_dir = os.getenv("PROCESSED_DIR", "./data/processed")
    Path(processed_dir).mkdir(parents=True, exist_ok=True)

    src = Path(src_path)
    archived_name = f"batch_{batch_id}__{src.name}"
    dest = Path(processed_dir) / archived_name

    shutil.move(str(src), str(dest))
    return str(dest)


def main() -> None:
    parser = argparse.ArgumentParser(description="Load a bank statement CSV into staging.")
    parser.add_argument("--format-id", required=True, help="YAML format id (filename without .yaml)")
    parser.add_argument("--file", required=True, help="Path to CSV file")
    parser.add_argument("--account-name", required=True, help="Account name (should match account.account_name)")
    parser.add_argument("--currency", required=False, help="Override currency (e.g., USD)")
    parser.add_argument("--archive", action="store_true", help="Move file to processed folder after successful load")

    args = parser.parse_args()

    csv_path = args.file
    if not Path(csv_path).exists():
        raise FileNotFoundError(f"CSV not found: {csv_path}")

    with get_db_session() as db:
        result = load_csv_to_staging(
            db,
            format_id=args.format_id,
            csv_path=csv_path,
            account_name=args.account_name,
            currency_override=args.currency,
        )

    print(f"Batch ID      : {result.batch_id}")
    print(f"Rows read     : {result.rows_read}")
    print(f"Rows inserted : {result.rows_inserted}")
    print(f"Status set to : Pending")

    if args.archive and result.rows_inserted > 0:
        archived_path = archive_file(csv_path, result.batch_id)
        print(f"Archived file : {archived_path}")
    elif args.archive:
        print("Archive skipped (no rows inserted).")


if __name__ == "__main__":
    main()
