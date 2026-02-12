from __future__ import annotations

import argparse
from datetime import datetime

from app.db import get_db_session
from app.accounts import AccountsService


def parse_date(s: str | None):
    if not s:
        return None
    return datetime.strptime(s, "%Y-%m-%d").date()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create an account record.")
    parser.add_argument("--account-name", required=True)
    parser.add_argument("--account-number", required=True)
    parser.add_argument("--bank-name", default=None)
    parser.add_argument("--account-type", default=None)
    parser.add_argument("--currency", default="USD")
    parser.add_argument("--active", default="ACTIVE")
    parser.add_argument("--location", default=None)
    parser.add_argument("--open-date", default=None, help="YYYY-MM-DD")
    parser.add_argument("--close-date", default=None, help="YYYY-MM-DD")
    parser.add_argument("--notes", default=None)

    args = parser.parse_args()

    with get_db_session() as db:
        svc = AccountsService(db)
        acct = svc.create_account(
            account_name=args.account_name,
            account_number=args.account_number,
            bank_name=args.bank_name,
            account_type=args.account_type,
            currency=args.currency,
            active=args.active,
            location=args.location,
            open_date=parse_date(args.open_date),
            close_date=parse_date(args.close_date),
            notes=args.notes,
        )

        print("Created account:")
        print(f"  account_id     : {acct.account_id}")
        print(f"  account_name   : {acct.account_name}")
        print(f"  account_number : {acct.account_number}")
        print(f"  bank_name      : {acct.bank_name}")
        print(f"  account_type   : {acct.account_type}")
        print(f"  currency       : {acct.currency}")
        print(f"  active         : {acct.active}")


if __name__ == "__main__":
    main()
