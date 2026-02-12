# scripts/promote_staging.py
from __future__ import annotations

import argparse
import logging
import os

from app.db import get_db_session
from app.promote_staging import StagingPromoter

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Promote staging rows into transaction_entries and archive."
    )

    group = parser.add_mutually_exclusive_group(required=False)
    group.add_argument("--batch-id", type=int, help="Process a specific batch_id")
    group.add_argument("--file-name", type=str, help="Process rows for a specific file_name")
    group.add_argument("--account-name", type=str, help="Process rows for a specific account_name")
    group.add_argument("--all", action="store_true", help="Process ALL pending rows")

    parser.add_argument(
        "--include-unresolved",
        action="store_true",
        help="Also process rows with status MISSING or MULTIPLE (re-try after adding rules).",
    )

    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Limit number of rows processed (useful for testing).",
    )

    args = parser.parse_args()

    with get_db_session() as db:
        promoter = StagingPromoter(db)
        summary = promoter.process(
            batch_id=args.batch_id,
            file_name=args.file_name,
            account_name=args.account_name,
            process_all=args.all,
            limit=args.limit,
            include_unresolved=args.include_unresolved,
        )

    print("Promotion complete:")
    for k, v in summary.items():
        print(f"  {k:>10}: {v}")


if __name__ == "__main__":
    main()
