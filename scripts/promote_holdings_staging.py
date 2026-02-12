"""
Promote Holdings Events from Staging to Production

This script promotes all records from holdings_events_staging to holdings_events table
by calling the backend service directly.

Usage:
    python -m scripts.promote_holdings_staging
    python -m scripts.promote_holdings_staging --dry-run

The script will:
1. Connect to the database
2. Call the promotion service
3. Display statistics about promoted records
"""

from __future__ import annotations

import argparse
import sys

from app.db import get_db_session


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Promote holdings events from staging to production.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
This script promotes all records from holdings_events_staging to holdings_events.

The promotion process:
  1. Validates each staging record
  2. Creates corresponding holdings_events records
  3. Links events to existing holdings
  4. Handles currency conversion if needed
  5. Updates staging record status to 'PROMOTED'

Example:
  python -m scripts.promote_holdings_staging
  python -m scripts.promote_holdings_staging --dry-run
        """
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview promotion without making changes"
    )

    args = parser.parse_args()

    print("=" * 80)
    print("Holdings Staging Promotion")
    print("=" * 80)

    if args.dry_run:
        print("\n🔍 DRY RUN MODE - No changes will be made\n")

    try:
        with get_db_session() as db:
            from app.services.holdings_promotion_service import promote_staging_data
            
            if args.dry_run:
                # For dry run, we could query staging and show what would be promoted
                from app.models import HoldingsEventsStaging
                from sqlalchemy import select, func
                
                pending_count = db.execute(
                    select(func.count())
                    .select_from(HoldingsEventsStaging)
                    .where(HoldingsEventsStaging.status == 'PENDING')
                ).scalar_one()
                
                print(f"📊 Records to promote: {pending_count}")
                print("\n✅ Dry run complete. Use without --dry-run to promote.")
                return
            
            # Actual promotion
            print("\n🚀 Starting promotion...\n")
            result = promote_staging_data(db)
            
            print("\n" + "=" * 80)
            print("✅ Promotion Complete!")
            print("=" * 80)
            print(f"\nResults:")
            print(f"  Total Processed: {result.get('total', 0)}")
            print(f"  Promoted: {result.get('promoted', 0)}")
            print(f"  Skipped: {result.get('skipped', 0)}")
            print(f"  Errors: {result.get('errors', 0)}")
            
            if result.get('message'):
                print(f"\nMessage: {result['message']}")
            
            print("\n" + "=" * 80)
            
    except Exception as e:
        print(f"\n❌ Error during promotion: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
