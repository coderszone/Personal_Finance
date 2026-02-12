"""
Test script to verify which database the application is connecting to.
"""
import os
from dotenv import load_dotenv

# Load .env
load_dotenv()

print("=" * 80)
print("Database Connection Test")
print("=" * 80)

# Check environment variables
print("\n1. Environment Variables from .env:")
print(f"   DATABASE_URL: {os.getenv('DATABASE_URL')}")
print(f"   DB_NAME: {os.getenv('DB_NAME')}")
print(f"   DB_USER: {os.getenv('DB_USER')}")
print(f"   DB_HOST: {os.getenv('DB_HOST')}")
print(f"   DB_PORT: {os.getenv('DB_PORT')}")

# Test actual connection
print("\n2. Testing Database Connection:")
try:
    from app.db import engine, DATABASE_URL
    print(f"   app.db.DATABASE_URL: {DATABASE_URL}")
    
    # Try to connect
    with engine.connect() as conn:
        result = conn.execute(text("SELECT current_database(), current_user"))
        db_name, db_user = result.fetchone()
        print(f"   ✅ Connected successfully!")
        print(f"   Current Database: {db_name}")
        print(f"   Current User: {db_user}")
        
        # Count some tables to verify
        from sqlalchemy import text
        result = conn.execute(text("SELECT COUNT(*) FROM account"))
        account_count = result.scalar()
        print(f"   Account records: {account_count}")
        
        result = conn.execute(text("SELECT COUNT(*) FROM holdings"))
        holdings_count = result.scalar()
        print(f"   Holdings records: {holdings_count}")
        
except Exception as e:
    print(f"   ❌ Connection failed: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 80)
