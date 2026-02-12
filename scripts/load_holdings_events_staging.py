import argparse
import sys
import os

# Ensure app is in path
sys.path.append(os.getcwd())

from app.db import SessionLocal
from app.services.holdings_staging_service import process_holdings_events_upload

def main():
    parser = argparse.ArgumentParser(description="Load Holdings Events from Excel to Staging")
    parser.add_argument("--file", required=True, help="Path to .xlsx file")
    parser.add_argument("--format", default="sheetname_holdings_columns_events_xlsx_v1", help="Format ID")
    parser.add_argument("--dry-run", action="store_true", help="Dry run (rollback transaction)")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.file):
        print(f"File not found: {args.file}")
        sys.exit(1)
        
    db = SessionLocal()
    try:
        with open(args.file, 'rb') as f:
            print(f"Processing {args.file} (Format: {args.format}, Dry-Run: {args.dry_run})...")
            result = process_holdings_events_upload(db, f, args.format, dry_run=args.dry_run)
            
        print("Done.")
        print(f"Inserted: {result.inserted_count}")
        print(f"Errors: {result.error_count}")
        if result.errors:
            print("Top Errors:")
            for e in result.errors:
                print(f" - {e}")
                
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    finally:
        db.close()

if __name__ == "__main__":
    main()
