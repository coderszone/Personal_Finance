import argparse
import logging
import sys
import os

# Add project root to sys.path
sys.path.append(os.getcwd())

from app.db import get_db_session
from app.services.currency_service import CurrencyService

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description="Load Currency Converter CSV")
    parser.add_argument("--file", required=True, help="Path to the CSV file (Date, Price)")
    parser.add_argument("--from-currency", required=True, help="From Currency (e.g. USD)")
    parser.add_argument("--to-currency", required=True, help="To Currency (e.g. INR)")
    parser.add_argument("--flip", action="store_true", help="Create inverse records (To -> From)")

    args = parser.parse_args()

    file_path = args.file
    if not os.path.exists(file_path):
        logger.error(f"File not found: {file_path}")
        sys.exit(1)

    with open(file_path, "rb") as f:
        content = f.read()

    logger.info(f"Processing file: {file_path}")
    logger.info(f"Conversion: {args.from_currency} -> {args.to_currency}")
    if args.flip:
        logger.info("Flip enabled: Will also create inverse rates.")

    with get_db_session() as db:
        svc = CurrencyService(db)
        try:
            count = svc.process_upload(
                file_content=content,
                from_currency=args.from_currency,
                to_currency=args.to_currency,
                create_flip=args.flip
            )
            logger.info(f"Successfully processed {count} records.")
        except Exception as e:
            logger.error(f"Error processing file: {e}")
            sys.exit(1)

if __name__ == "__main__":
    main()
