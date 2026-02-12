# app/accounts.py
from __future__ import annotations

from datetime import date
from typing import Optional

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.models import Account


class AccountsService:
    def __init__(self, db: Session):
        self.db = db

    def create_account(
        self,
        *,
        account_name: str,
        account_number: str,
        bank_name: Optional[str] = None,
        account_type: Optional[str] = None,
        open_date: Optional[date] = None,
        active: Optional[str] = "ACTIVE",
        location: Optional[str] = None,
        currency: Optional[str] = "USD",
        close_date: Optional[date] = None,
        notes: Optional[str] = None,
    ) -> Account:
        acct = Account(
            account_name=account_name,
            bank_name=bank_name,
            account_type=account_type,
            account_number=account_number,
            open_date=open_date,
            active=active,
            location=location,
            currency=currency,
            close_date=close_date,
            notes=notes,
        )

        self.db.add(acct)
        try:
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            # Raise a friendly error message (you can customize later)
            raise ValueError(f"Account create failed due to uniqueness constraint: {e}") from e

        self.db.refresh(acct)
        return acct

    def update_account(
        self,
        account_id: int,
        *,
        account_name: Optional[str] = None,
        bank_name: Optional[str] = None,
        account_type: Optional[str] = None,
        account_number: Optional[str] = None,
        open_date: Optional[date] = None,
        active: Optional[str] = None,
        location: Optional[str] = None,
        currency: Optional[str] = None,
        close_date: Optional[date] = None,
        notes: Optional[str] = None,
    ) -> Account:
        acct = self.db.get(Account, account_id)
        if not acct:
            raise ValueError(f"Account not found: {account_id}")

        if account_name is not None:
            acct.account_name = account_name
        if bank_name is not None:
            acct.bank_name = bank_name
        if account_type is not None:
            acct.account_type = account_type
        if account_number is not None:
            acct.account_number = account_number
        if open_date is not None:
            acct.open_date = open_date
        if active is not None:
            acct.active = active
        if location is not None:
            acct.location = location
        if currency is not None:
            acct.currency = currency
        if close_date is not None:
            acct.close_date = close_date
        if notes is not None:
            acct.notes = notes

        # ensure last_updated_dttm changes even without DB trigger
        acct.last_updated_dttm = func.now()

        try:
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            raise ValueError(f"Account update failed due to uniqueness constraint: {e}") from e

        self.db.refresh(acct)
        return acct

    def delete_account(self, account_id: int, *, soft_delete: bool = True) -> None:
        acct = self.db.get(Account, account_id)
        if not acct:
            raise ValueError(f"Account not found: {account_id}")

        if soft_delete:
            acct.active = "INACTIVE"
            acct.last_updated_dttm = func.now()
            self.db.commit()
            return

        self.db.delete(acct)
        self.db.commit()

    def get_account_by_name(self, account_name: str) -> Optional[Account]:
        stmt = select(Account).where(Account.account_name == account_name)
        return self.db.execute(stmt).scalars().first()
