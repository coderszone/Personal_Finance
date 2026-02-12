import subprocess
import sys
import logging
import os

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))

SCRIPTS = [
    "scripts/load_holdings_type_config.py",
    "scripts/load_holdings_class_config.py",
    "scripts/load_holdings_events_config.py",
    "scripts/load_holdings_type_class_event_config.py",
]

def main():
    logger.info("Starting bulk load of all holdings configuration tables...")
    
    # Pass through arguments if any?
    # Simple wrapper: just run them in order.
    # Optionally we could forward --dry-run or --truncate if passed to this script.
    
    import argparse
    parser = argparse.ArgumentParser(description="Load all holdings config tables in order.")
    parser.add_argument("--dry-run", action="store_true", help="Dry run for all scripts")
    parser.add_argument("--truncate", action="store_true", help="Truncate tables first")
    args = parser.parse_args()
    
    cmd_args = []
    if args.dry_run:
        cmd_args.append("--dry-run")
    if args.truncate:
        cmd_args.append("--truncate")
        
    for script in SCRIPTS:
        cmd = [sys.executable, script] + cmd_args
        logger.info(f"Running: {' '.join(cmd)}")
        try:
            subprocess.run(cmd, check=True)
        except subprocess.CalledProcessError as e:
            logger.error(f"Script {script} failed with exit code {e.returncode}")
            sys.exit(e.returncode)
            
    logger.info("All holdings configuration loaded successfully.")

if __name__ == "__main__":
    main()
