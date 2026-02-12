import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from app.db import engine
from sqlalchemy import text

def migrate():
    with engine.connect() as conn:
        print("Migrating exchange_rates table...")
        # PostgreSQL syntax to alter column type
        # NUMERIC(28, 10) allows up to 28 digits total, 10 after decimal point. 
        # Fits existing data (was 18,4) without data loss.
        stmt = text("ALTER TABLE exchange_rates ALTER COLUMN conversion_factor TYPE NUMERIC(28, 10);")
        conn.execute(stmt)
        conn.commit()
        print("Migration complete.")

if __name__ == "__main__":
    migrate()
