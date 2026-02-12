#!/usr/bin/env python3
"""
Test if the script can even be imported and run basic checks.
"""
import sys
import os

print("=" * 80)
print("DIAGNOSTIC TEST FOR load_transaction_types_for_accounts.py")
print("=" * 80)

# Test 1: Check if we're in the right directory
print(f"\n1. Current directory: {os.getcwd()}")

# Test 2: Check if script file exists
script_path = "scripts/load_transaction_types_for_accounts.py"
print(f"2. Script exists: {os.path.exists(script_path)}")

# Test 3: Try to import the script
print("\n3. Attempting to import script...")
try:
    sys.path.insert(0, os.getcwd())
    from scripts import load_transaction_types_for_accounts
    print("   ✅ Import successful")
except Exception as e:
    print(f"   ❌ Import failed: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Test 4: Check if main function exists
print("\n4. Checking for main() function...")
if hasattr(load_transaction_types_for_accounts, 'main'):
    print("   ✅ main() function exists")
else:
    print("   ❌ main() function NOT found")

# Test 5: Try running with test args
print("\n5. Attempting to run main() with test args...")
sys.argv = [
    'test',
    '--file', 'setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_testing_2869.csv',
    '--accounts', 'Chase_Checking_2869',
    '--dry-run'
]

try:
    load_transaction_types_for_accounts.main()
    print("\n✅ Script executed successfully")
except SystemExit as e:
    print(f"\n⚠️  Script exited with code: {e.code}")
except Exception as e:
    print(f"\n❌ Script failed with error: {e}")
    import traceback
    traceback.print_exc()

print("\n" + "=" * 80)
