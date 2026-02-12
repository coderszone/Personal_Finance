import argparse
import logging
import os
import sys

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db import get_db_session
from app.services.holdings_config_loader import load_yaml_config, load_rules_config_table

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))

def main():
    parser = argparse.ArgumentParser(description="Load holdings_type_class_event_config from CSV.")
    parser.add_argument("--file", help="Path to CSV file", default="config/holdings_seed/holdings_type_class_event_config_seed.csv")
    parser.add_argument("--format-id", help="Format ID", default="holdings_config")
    parser.add_argument("--dry-run", action="store_true", help="Dry run")
    parser.add_argument("--truncate", action="store_true", help="Truncate table first")
    
    args = parser.parse_args()
    
    config_path = f"config/holdings_formats/{args.format_id}.yaml"
    config = load_yaml_config(config_path)
    
    logger.info(f"Loading {args.file} into holdings_type_class_event_config...")
    
    with get_db_session() as db:
        stats = load_rules_config_table(
            db, 
            args.file,
            config, 
            dry_run=args.dry_run, 
            truncate=args.truncate
        )
        
    print(stats)

if __name__ == "__main__":
    main()
