# app/transaction_types.py
from __future__ import annotations

import logging
import os
from typing import Optional, Sequence

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.sql import func

from app.models import Account, CategoryMappingConfig, TransactionType

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


class TransactionTypesService:
    """
    CRUD service for transaction_type table.

    Enhancements:
      - Validates (category, subcategory) combination using category_mapping
      - Listing supports:
          * all records (no account filter)
          * a single account
          * multiple accounts
    """

    def __init__(self, db: Session):
        self.db = db

    def _assert_account_exists(self, account_name: str) -> None:
        stmt = select(Account.account_name).where(Account.account_name == account_name)
        exists = self.db.execute(stmt).scalar()
        if not exists:
            raise ValueError(f"Account '{account_name}' does not exist. Create account first.")

    def _assert_category_pair_valid(self, category: Optional[str], subcategory: Optional[str]) -> None:
        """
        Enforce valid combinations:
          - If one is provided, both must be provided
          - If both provided, must exist in category_mapping (active='Y')
        """
        cat = category.strip() if isinstance(category, str) else None
        sub = subcategory.strip() if isinstance(subcategory, str) else None

        if (cat and not sub) or (sub and not cat):
            raise ValueError("Both category and subcategory must be provided together.")

        # Allow both None (e.g., draft/unclassified)
        if not cat and not sub:
            return

        stmt = select(CategoryMappingConfig.category_mapping_config_id).where(
            CategoryMappingConfig.category == cat,
            CategoryMappingConfig.subcategory == sub,
            CategoryMappingConfig.active == "Y",
        )
        exists = self.db.execute(stmt).scalar()
        if not exists:
            raise ValueError(
                f"Invalid category/subcategory combination: ({cat}, {sub}). "
                "Add it to category_mapping first."
            )

    def create_transaction_type(
        self,
        *,
        account_name: str,
        category: Optional[str] = None,
        subcategory: Optional[str] = None,
        description: Optional[str] = None,
        short_description: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> TransactionType:
        """Create a new transaction_type entry."""
        self._assert_account_exists(account_name)
        self._assert_category_pair_valid(category, subcategory)

        # Helper to get account ID
        acct_obj = self.db.execute(select(Account).where(Account.account_name == account_name)).scalar_one()

        obj = TransactionType(
            account_id=acct_obj.account_id,
            category=category.strip() if isinstance(category, str) else category,
            subcategory=subcategory.strip() if isinstance(subcategory, str) else subcategory,
            description=description,
            short_description=short_description,
            notes=notes,
        )

        self.db.add(obj)
        try:
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            logger.exception("Failed to create transaction_type")
            raise ValueError(f"Create failed: {e}") from e

        self.db.refresh(obj)
        logger.info(
            "Created transaction_type: id=%s account=%s category=%s subcategory=%s",
            obj.transaction_type_id,
            account_name,
            obj.category,
            obj.subcategory,
        )
        return obj

    def update_transaction_type(
        self,
        transaction_type_id: int,
        *,
        category: Optional[str] = None,
        subcategory: Optional[str] = None,
        description: Optional[str] = None,
        short_description: Optional[str] = None,
        notes: Optional[str] = None,
    ) -> TransactionType:
        """
        Update an existing transaction_type row by primary key.
        Only fields passed as non-None are updated.
        """
        obj = self.db.get(TransactionType, transaction_type_id)
        if not obj:
            raise ValueError(f"transaction_type not found: {transaction_type_id}")

        # Determine what the final category/subcategory would be after update,
        # then validate that pair.
        new_cat = obj.category if category is None else category
        new_sub = obj.subcategory if subcategory is None else subcategory
        self._assert_category_pair_valid(new_cat, new_sub)

        if category is not None:
            obj.category = category.strip() if isinstance(category, str) else category
        if subcategory is not None:
            obj.subcategory = subcategory.strip() if isinstance(subcategory, str) else subcategory
        if description is not None:
            obj.description = description
        if short_description is not None:
            obj.short_description = short_description
        if notes is not None:
            obj.notes = notes

        # Ensure last_updated_dttm changes even without a DB trigger
        obj.last_updated_dttm = func.now()

        try:
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            logger.exception("Failed to update transaction_type id=%s", transaction_type_id)
            raise ValueError(f"Update failed: {e}") from e

        self.db.refresh(obj)
        logger.info("Updated transaction_type: id=%s", obj.transaction_type_id)
        return obj

    def delete_transaction_type(self, transaction_type_id: int) -> None:
        """Hard delete by primary key."""
        obj = self.db.get(TransactionType, transaction_type_id)
        if not obj:
            raise ValueError(f"transaction_type not found: {transaction_type_id}")

        self.db.delete(obj)
        try:
            self.db.commit()
        except IntegrityError as e:
            self.db.rollback()
            logger.exception("Failed to delete transaction_type id=%s", transaction_type_id)
            raise ValueError(f"Delete failed: {e}") from e

        logger.info("Deleted transaction_type: id=%s", transaction_type_id)

    def list_transaction_types(
        self,
        *,
        account_name: Optional[str] = None,
        account_names: Optional[Sequence[str]] = None,
        limit: Optional[int] = None,
        offset: int = 0,
    ) -> list[TransactionType]:
        """
        List transaction_type rows.

        Filters:
          - If neither account_name nor account_names is provided: returns ALL rows.
          - If account_name is provided: returns rows for that account.
          - If account_names is provided: returns rows for those accounts (IN clause).

        Pagination:
          - limit/offset provided for future UI tables.
        """
        if account_name and account_names:
            raise ValueError("Provide either account_name OR account_names, not both.")

        stmt = select(TransactionType).order_by(TransactionType.acct_tran_desc_category_role_map_config_id.asc())

        if account_name:
            # Resolve
            res = self.db.execute(select(Account.account_id).where(Account.account_name == account_name)).scalar_one_or_none()
            if res:
                stmt = stmt.where(TransactionType.account_id == res)
            else:
                # Name provided but not found -> empty result
                stmt = stmt.where(TransactionType.account_id == -1)
        elif account_names:
            cleaned = [a.strip() for a in account_names if a and a.strip()]
            if cleaned:
                # Resolve
                res_ids = self.db.execute(select(Account.account_id).where(Account.account_name.in_(cleaned))).scalars().all()
                if res_ids:
                     stmt = stmt.where(TransactionType.account_id.in_(res_ids))
                else:
                     stmt = stmt.where(TransactionType.account_id == -1)

        if offset and offset > 0:
            stmt = stmt.offset(offset)
        if limit is not None:
            stmt = stmt.limit(limit)

        rows = list(self.db.execute(stmt).scalars().all())
        logger.info(
            "Listed transaction_types: count=%d filter_account=%s filter_accounts=%s limit=%s offset=%s",
            len(rows),
            account_name,
            list(account_names) if account_names else None,
            limit,
            offset,
        )
        return rows

    # Backwards-compatible alias (optional)
    def list_transaction_types_for_account(self, account_name: str) -> list[TransactionType]:
        """Compatibility wrapper for older calls."""
        return self.list_transaction_types(account_name=account_name)
