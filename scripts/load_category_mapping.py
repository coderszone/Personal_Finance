# scripts/load_category_mapping.py
from __future__ import annotations

import argparse
import logging
import os
from pathlib import Path


from app.db import get_db_session
from app.services.category_mapping_loader import load_category_mapping_csv

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Load category_mapping from CSV into Postgres.")
    parser.add_argument(
        "--file",
        default="config/transaction_type/category_mapping.csv",
        help="Path to category_mapping CSV (default: config/transaction_type/category_mapping.csv)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print what would be inserted without writing to DB.",
    )
    args = parser.parse_args()

    logger.info("Loading category_mapping CSV: %s (dry_run=%s)", args.file, args.dry_run)
    
    with get_db_session() as db:
        result = load_category_mapping_csv(db, args.file, dry_run=args.dry_run)
    
    # Print logs if needed, or just let logger handle it (service uses logger)
    # The result dict also contains logs if we want to print them explicitly to stdout if logger is quiet
    
    logger.info("Done. Result: %s", result)
    print(result)


if __name__ == "__main__":
    main()
