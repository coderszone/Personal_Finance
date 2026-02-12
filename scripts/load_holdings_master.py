import argparse
import logging
import os
import sys

# Ensure app can be imported
sys.path.append(os.getcwd())

from app.db import get_db_session
from app.services.holdings_service import process_holdings_upload

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description="Load Holdings Master from CSV/Excel")
    parser.add_argument("--file", required=True, help="Path to CSV or Excel file")
    parser.add_argument("--dry-run", action="store_true", help="Validate without committing")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.file):
        logger.error(f"File not found: {args.file}")
        sys.exit(1)
        
    logger.info(f"Processing {args.file} (Dry Run: {args.dry_run})...")
    
    with get_db_session() as db:
        try:
            # We open as binary for pandas/service compatibility
            with open(args.file, 'rb') as f:
                res = process_holdings_upload(db, f, os.path.basename(args.file), dry_run=args.dry_run)
                
            logger.info("--------- Summary ---------")
            logger.info(f"Rows in File:      {res.rows_in_file}")
            logger.info(f"Inserted:          {res.inserted_count}")
            logger.info(f"Skipped (Existing):{res.skipped_existing_count}")
            logger.info(f"Errors:            {len(res.errors)}")
            
            if res.errors:
                logger.error("Errors encountered:")
                for e in res.errors:
                    logger.error(f"  Row {e['row_number']}: {e['message']}")
            
            logger.info("---------------------------")
            
        except Exception as e:
            logger.error(f"Critical Error: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()
