# app/promote_staging.py
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional

from datetime import date
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.config import PROMOTE_MIN_TOKENS
from app.models import Staging, StagingArchive, TransactionEntry, TransactionType, AcctTDCRMOverrideMapConfig
from app.services.currency_service import CurrencyService

logger = logging.getLogger(__name__)
if not logger.handlers:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))


# ----------------------------
# Status constants
# ----------------------------
STATUS_PENDING = "PENDING"
STATUS_PROCESSING = "PROCESSING"
STATUS_PROCESSED = "PROCESSED"
STATUS_DUPLICATE = "DUPLICATE"
STATUS_MISSING = "MISSING"
STATUS_MULTIPLE = "MULTIPLE"
STATUS_ERROR = "ERROR"


@dataclass
class AssignCategoryResult:
    category: str
    subcategory: Optional[str]
    short_description: Optional[str]
    prediction_percentage: int
    role: Optional[str] = None
    sub_role: Optional[str] = None


def normalize_description(s: str, strip_prefixes: bool = True) -> str:
    """
    Canonical normalization for transaction matching.

    Rules:
    - Uppercase
    - Replace non-letters with space (drops digits and special chars)
    - Collapse multiple spaces to a single space
    - Trim
    - If strip_prefixes=True, remove SP/SQ/TST etc.
    """
    if not s:
        return ""

    s = str(s).upper()

    # Replace anything not A–Z with space (drops numbers & symbols)
    s = re.sub(r"[^A-Z]", " ", s)

    # Collapse multiple spaces
    s = re.sub(r"\s+", " ", s).strip()

    # Drop common service provider prefixes (SP, SQ, TST) if requested
    if strip_prefixes:
        prefixes = ["SP ", "SQ ", "TST "]
        for p in prefixes:
            if s.startswith(p):
                s = s[len(p):].strip()
                break

    return s


def tokenize_description(s: str) -> set[str]:
    """
    Tokenize a normalized description into a set of tokens.
    Because normalize_description already removes digits, tokenization is simple.
    """
    norm = normalize_description(s)
    if not norm:
        return set()
    return set(norm.split(" "))


def _is_prefix_match(long_text: str, prefix: str) -> bool:
    """
    True if `long_text` starts with `prefix` on a word boundary.
    Both inputs are assumed already normalized (A-Z and spaces).
    """
    if not long_text or not prefix:
        return False
    if long_text == prefix:
        return True
    # Must be prefix followed by a space (word boundary)
    return long_text.startswith(prefix + " ")


class StagingPromoter:
    """
    Promotion flow:
      staging (Pending/Missing/Multiple) -> Processing -> (DUPLICATE / MULTIPLE / MISSING / Processed)
      If Processed:
        - insert into transaction_entries
        - insert into staging_archive
        - delete from staging
    """

    def __init__(self, db: Session):
        self.db = db
        # Cache: account -> normalized_desc -> list[TransactionType]
        # We need two caches: one for strict (unstripped) rules, one for loose (stripped) rules
        self._tt_index_strict: dict[str, dict[str, list[TransactionType]]] = {}
        self._tt_index_stripped: dict[str, dict[str, list[TransactionType]]] = {}
        # Cache: account -> (date, normalized_desc) -> AcctTDCRMOverrideMapConfig
        self._tto_index: dict[str, dict[tuple[date, str], AcctTDCRMOverrideMapConfig]] = {}

    def process(
        self,
        *,
        batch_id: Optional[int] = None,
        file_name: Optional[str] = None,
        account_name: Optional[str] = None,
        process_all: bool = False,
        limit: Optional[int] = None,
        include_unresolved: bool = False,
    ) -> dict[str, int]:
        """
        Process staging rows by filter (batch_id OR file_name OR account_name OR ALL).

        Default: processes only Pending.
        If include_unresolved=True: also processes MISSING and MULTIPLE.
        """
        if process_all:
            batch_id = file_name = account_name = None

        # Allowed statuses to pull + process
        allowed_statuses = {STATUS_PENDING}
        if include_unresolved:
            allowed_statuses.update({STATUS_MISSING, STATUS_MULTIPLE})

        stmt = select(Staging).where(Staging.processed_status.in_(allowed_statuses))

        if batch_id is not None:
            stmt = stmt.where(Staging.batch_id == batch_id)
        if file_name is not None:
            stmt = stmt.where(Staging.file_name == file_name)
        if account_name is not None:
            stmt = stmt.where(Staging.account_name == account_name)

        stmt = stmt.order_by(Staging.transaction_staging_id.asc())
        if limit is not None:
            stmt = stmt.limit(limit)

        rows = list(self.db.execute(stmt).scalars().all())
        logger.info(
            "Promotion start: rows=%d filters=%s allowed_statuses=%s",
            len(rows),
            {
                "batch_id": batch_id,
                "file_name": file_name,
                "account_name": account_name,
                "all": process_all,
                "limit": limit,
                "include_unresolved": include_unresolved,
            },
            sorted(list(allowed_statuses)),
        )

        summary = {
            "picked": 0,
            "processed": 0,
            "duplicate": 0,
            "missing": 0,
            "multiple": 0,
            "error": 0,
            "skipped": 0,
        }

        for r in rows:
            summary["picked"] += 1
            try:
                outcome = self._process_one(r.transaction_staging_id, allowed_statuses=allowed_statuses)

                if outcome == STATUS_PROCESSED:
                    summary["processed"] += 1
                elif outcome == STATUS_DUPLICATE:
                    summary["duplicate"] += 1
                elif outcome == STATUS_MISSING:
                    summary["missing"] += 1
                elif outcome == STATUS_MULTIPLE:
                    summary["multiple"] += 1
                elif outcome == "SKIPPED":
                    summary["skipped"] += 1
                else:
                    summary["error"] += 1
            except Exception:
                summary["error"] += 1

        logger.info("Promotion summary: %s", summary)
        return summary

    def _process_one(self, transaction_staging_id: int, *, allowed_statuses: set[str]) -> str:
        """
        Implements the per-row loop.
        Returns the final outcome status.
        """
        row = self.db.get(Staging, transaction_staging_id)
        if not row:
            logger.warning("Staging row not found: transaction_staging_id=%s", transaction_staging_id)
            return STATUS_ERROR

        # Allow reprocessing MISSING/MULTIPLE when caller enabled it.
        if (row.processed_status or "") not in allowed_statuses:
            logger.info(
                "Skipping transaction_staging_id=%s because status=%s not in allowed_statuses=%s",
                transaction_staging_id,
                row.processed_status,
                sorted(list(allowed_statuses)),
            )
            return "SKIPPED"

        # Move to Processing for this attempt (but don't commit yet)
        row.processed_status = STATUS_PROCESSING
        self.db.flush()  # Flush to database but don't commit

        try:
            # Duplicate check
            if self.is_duplicate(transaction_staging_id):
                row = self.db.get(Staging, transaction_staging_id)
                if row:
                    row.processed_status = STATUS_DUPLICATE
                    row.prediction_percentage = None
                    self.db.commit()
                logger.info("Marked DUPLICATE: transaction_staging_id=%s", transaction_staging_id)
                return STATUS_DUPLICATE

            # Assign category
            cat_res = self.assign_category(transaction_staging_id)

            row = self.db.get(Staging, transaction_staging_id)
            if not row:
                return STATUS_ERROR

            row.prediction_percentage = Decimal(cat_res.prediction_percentage)

            if cat_res.category == STATUS_MULTIPLE:
                row.processed_status = STATUS_MULTIPLE
                self.db.commit()
                logger.info(
                    "Marked MULTIPLE: transaction_staging_id=%s pct=%s",
                    transaction_staging_id,
                    cat_res.prediction_percentage,
                )
                return STATUS_MULTIPLE

            if cat_res.category == STATUS_MISSING:
                row.processed_status = STATUS_MISSING
                self.db.commit()
                logger.info("Marked MISSING: transaction_staging_id=%s", transaction_staging_id)
                return STATUS_MISSING

            # Move record (this will commit internally)
            self.move_record(
                transaction_staging_id=transaction_staging_id,
                category=cat_res.category,
                subcategory=cat_res.subcategory,
                short_description=cat_res.short_description,
                role=cat_res.role,
                sub_role=cat_res.sub_role,
                prediction_percentage=cat_res.prediction_percentage,
            )
            return STATUS_PROCESSED
            
        except Exception as e:
            # If any error occurs, reset status back to original allowed status
            self.db.rollback()
            row = self.db.get(Staging, transaction_staging_id)
            if row:
                # Reset to PENDING so it can be retried
                row.processed_status = STATUS_PENDING
                self.db.commit()
                logger.error("Error processing transaction_staging_id=%s, reset to PENDING: %s", transaction_staging_id, e)
            return STATUS_ERROR

    # ----------------------------
    # is_duplicate
    # ----------------------------
    def is_duplicate(self, transaction_staging_id: int) -> bool:
        """
        Duplicate criteria:
          (account_name, date, description, amount)

        If criteria not present in transaction_entries => False

        Else:
          A = count in staging (ignore status) for same batch_id
              + count in staging_archive (status=Processed) for same batch_id
          B = count in transaction_entries
          If A > B => False (valid)
          Else => True (duplicate)
        """
        s = self.db.get(Staging, transaction_staging_id)
        if not s:
            return False

        account = s.account_name
        txn_date = s.transaction_date
        desc = s.description
        amt = s.transaction_amount
        batch_id = s.batch_id

        if not (account and txn_date and desc is not None and amt is not None):
            return False

        # Resolve account_id for duplicates check in TransactionEntry
        from app.models import Account
        acct_id = self.db.execute(select(Account.account_id).where(Account.account_name == account)).scalar_one_or_none()
        if not acct_id:
            # If account unknown, can't be in TransactionEntry (FK enforced usually? or if nullable, assume different)
            # If we don't have ID, we rely on staging archive check?
            # But duplicate logic implies checking history.
            # If ID not found, count in TE is 0.
            b = 0
        else:
            # B: count in transaction_entries
            b_stmt = select(func.count()).select_from(TransactionEntry).where(
                and_(
                    TransactionEntry.account_id == acct_id,
                    TransactionEntry.transaction_date == txn_date,
                    TransactionEntry.transaction_amount == amt,
                    TransactionEntry.description == desc,
                )
            )
            b = int(self.db.execute(b_stmt).scalar() or 0)
        
        if b == 0:
            return False

        # A1: count in staging (ignore status) for same batch
        a1_stmt = select(func.count()).select_from(Staging).where(
            and_(
                Staging.batch_id == batch_id,
                Staging.account_name == account,
                Staging.transaction_date == txn_date,
                Staging.transaction_amount == amt,
                Staging.description == desc,
            )
        )
        a1 = int(self.db.execute(a1_stmt).scalar() or 0)

        # A2: count in staging_archive (Processed only) for same batch
        a2_stmt = select(func.count()).select_from(StagingArchive).where(
            and_(
                StagingArchive.batch_id == batch_id,
                StagingArchive.account_name == account,
                StagingArchive.transaction_date == txn_date,
                StagingArchive.transaction_amount == amt,
                StagingArchive.description == desc,
                StagingArchive.processed_status == STATUS_PROCESSED,
            )
        )
        a2 = int(self.db.execute(a2_stmt).scalar() or 0)

        a = a1 + a2
        logger.debug("Duplicate check transaction_staging_id=%s A=%s B=%s", transaction_staging_id, a, b)

        return a <= b

    # ----------------------------
    # assign_category
    # ----------------------------
    def assign_category(self, transaction_staging_id: int) -> AssignCategoryResult:
        """
        Uses staging.description to match against transaction_type.description.
        Strategy:
          0. CHECK OVERRIDES: (Date, Normalized Description)
          1. Try Exact Match against Strict Index (Rules are NOT stripped of prefixes).
          2. If MISSING or MULTIPLE, try Exact Match against Stripped Index (Rules ARE stripped).
        """
        s = self.db.get(Staging, transaction_staging_id)
        if not s:
            return AssignCategoryResult(STATUS_MISSING, STATUS_MISSING, STATUS_MISSING, 100)

        account = s.account_name or ""
        raw_desc = s.description or ""
        txn_date = s.transaction_date

        # 1. Normalize Staging Description (Always stripped)
        norm_desc = normalize_description(raw_desc, strip_prefixes=True)
        if not norm_desc:
            return AssignCategoryResult(STATUS_MISSING, STATUS_MISSING, STATUS_MISSING, 100)

        # 0. Check Override
        if txn_date:
            tto_index = self._get_tto_index(account)
            # Use normalized description for override match too?
            # User said "The description should be matched against the normalized values"
            if (txn_date, norm_desc) in tto_index:
                ovr = tto_index[(txn_date, norm_desc)]
                logger.info("Found override match for transaction_staging_id=%s", transaction_staging_id)
                # Override maps to explicit category/sub/role. Short desc? Use override description or original?
                # Usually we want consistent short desc. Use override description if provided?
                # Or maybe user provided specific fields.
                # Assuming override.description is the MATCHING pattern, not proper result desc.
                # But override has category/sub etc.
                return AssignCategoryResult(
                    category=ovr.category or "",
                    subcategory=ovr.subcategory,
                    short_description=ovr.short_description or raw_desc,  # Use override short_description if present
                    prediction_percentage=100,
                    role=ovr.role,
                    sub_role=ovr.sub_role
                )

        tokens = norm_desc.split(" ")

        # --- Pass 1: Strict Index (Rules unstripped) ---
        strict_index = self._get_tt_index(account, strip_prefixes=False)
        res_strict = self._run_match_loop(tokens, strict_index)

        # If found unique match, perfect.
        if res_strict.category not in (STATUS_MISSING, STATUS_MULTIPLE):
             return res_strict

        # --- Pass 2: Stripped Index (Rules stripped) ---
        # User requested: "if we have MISSING OR MULTIPLE, perform... normalize the transaction_type"
        stripped_index = self._get_tt_index(account, strip_prefixes=True)
        res_stripped = self._run_match_loop(tokens, stripped_index)

        # If Pass 2 finds a unique match, return it.
        if res_stripped.category not in (STATUS_MISSING, STATUS_MULTIPLE):
            logger.info("Match found via Stripped Index fallback for transaction_staging_id=%s", transaction_staging_id)
            return res_stripped
        
        # If both are multiple or missing, prefer the strict result (or stripped if strict was missing?)
        # If strict was MULTIPLE, likely stripped is also MULTIPLE (or worse).
        # Return strict result as default if no improvement.
        return res_strict

    def _run_match_loop(self, tokens: list[str], index: dict[str, list[TransactionType]]) -> AssignCategoryResult:
        """
        Runs the right-trim exact match loop against the provided index.
        """
        current_tokens = list(tokens)
        min_tokens = PROMOTE_MIN_TOKENS
        # Ensure we don't loop forever if tokens are empty
        if not current_tokens:
             return AssignCategoryResult(STATUS_MISSING, STATUS_MISSING, STATUS_MISSING, 100)

        while len(current_tokens) >= min_tokens or (len(tokens) < min_tokens and len(current_tokens) == len(tokens)):
            candidate = " ".join(current_tokens)
            
            # Exact Match Only
            matched_tts = index.get(candidate, [])
            matches = list(set(matched_tts))
            
            if len(matches) == 1:
                t = matches[0]
                return AssignCategoryResult(t.category or "", t.subcategory, t.short_description, 100, t.role, t.sub_role)
            
            if len(matches) > 1:
                pct = int(round(100 / len(matches)))
                return AssignCategoryResult(STATUS_MULTIPLE, None, None, pct)
            
            if len(current_tokens) <= min_tokens:
                 break
            
            current_tokens.pop()

        return AssignCategoryResult(STATUS_MISSING, STATUS_MISSING, STATUS_MISSING, 100)


    def _get_tt_index(self, account_name: str, strip_prefixes: bool) -> dict[str, list[TransactionType]]:
        """
        Returns { normalized_desc: [TransactionType objects] } for the given account.
        """
        if not account_name:
            return {}

        cache = self._tt_index_stripped if strip_prefixes else self._tt_index_strict
        
        if account_name in cache:
            return cache[account_name]

        # Resolve account_id
        # We need to import Account if not present. It needs to be queried.
        # Assuming db session available.
        # Lazy import to avoid circular dep if any?
        from app.models import Account
        
        acct_id = self.db.execute(select(Account.account_id).where(Account.account_name == account_name)).scalar_one_or_none()
        if not acct_id:
            logger.warning("Account not found for rules lookup: %s", account_name)
            return {}

        stmt = select(TransactionType).where(TransactionType.account_id == acct_id)
        rows = list(self.db.execute(stmt).scalars().all())
        
        index: dict[str, list[TransactionType]] = {}
        for r in rows:
            desc = r.description or ""
            norm = normalize_description(desc, strip_prefixes=strip_prefixes)
            if not norm:
                continue
            if norm not in index:
                index[norm] = []
            index[norm].append(r)
            
        cache[account_name] = index
        logger.info("Index built (strip=%s) for account=%s (id=%s): %d keys", strip_prefixes, account_name, acct_id, len(index))
        return index

    def _get_tto_index(self, account_name: str) -> dict[tuple[date, str], AcctTDCRMOverrideMapConfig]:
        """
        Returns { (date, normalized_desc): AcctTDCRMOverrideMapConfig } for the given account.
        Only active overrides are loaded.
        """
        if not account_name:
            return {}

        if account_name in self._tto_index:
            return self._tto_index[account_name]

        # Resolve account_id
        from app.models import Account
        acct_id = self.db.execute(select(Account.account_id).where(Account.account_name == account_name)).scalar_one_or_none()
        if not acct_id:
             # Just return empty if account not found
             return {}

        stmt = select(AcctTDCRMOverrideMapConfig).where(
            AcctTDCRMOverrideMapConfig.account_id == acct_id
        )
        rows = list(self.db.execute(stmt).scalars().all())

        index: dict[tuple[date, str], AcctTDCRMOverrideMapConfig] = {}
        for r in rows:
            if not r.transaction_date or not r.description:
                continue
            # Normalize description to match incoming staging logic
            # Using strip_prefixes=True to match "normalized values" requirement
            norm = normalize_description(r.description, strip_prefixes=True)
            if not norm:
                continue
            
            # If duplicates, last one wins or generic?
            # Assuming unique constraint or random winner.
            index[(r.transaction_date, norm)] = r

        self._tto_index[account_name] = index
        logger.info("Override Index built for account=%s (id=%s): %d keys", account_name, acct_id, len(index))
        return index

    # ----------------------------
    # move_record
    # ----------------------------
    def move_record(
        self,
        *,
        transaction_staging_id: int,
        category: str,
        subcategory: Optional[str],
        short_description: Optional[str],
        role: Optional[str],
        sub_role: Optional[str],
        prediction_percentage: int,
    ) -> None:
        """
        - Insert into transaction_entries (includes description + short_description)
        - Insert into staging_archive
        - Delete from staging
        """
        s = self.db.get(Staging, transaction_staging_id)
        if not s:
            return

        try:
            # Calculate USD and INR amounts
            svc = CurrencyService(self.db)
            tx_currency = (s.currency or "").strip().upper()
            tx_amount = s.transaction_amount or Decimal(0)
            tx_date = s.transaction_date
            
            usd_amt = 0
            inr_amt = 0
            
            if tx_currency == "USD":
                usd_amt = int(tx_amount)
                inr_amt = svc.convert_currency_for_MMYY(
                    from_currency="USD", 
                    to_currency="INR", 
                    amount=Decimal(usd_amt), 
                    transaction_date=tx_date
                )
            elif tx_currency == "INR":
                inr_amt = int(tx_amount)
                usd_amt = svc.convert_currency_for_MMYY(
                    from_currency="INR", 
                    to_currency="USD", 
                    amount=Decimal(inr_amt), 
                    transaction_date=tx_date
                )
            else:
                # Other currency -> USD -> INR
                usd_amt = svc.convert_currency_for_MMYY(
                    from_currency=tx_currency, 
                    to_currency="USD", 
                    amount=tx_amount, 
                    transaction_date=tx_date
                )
                inr_amt = svc.convert_currency_for_MMYY(
                    from_currency="USD", 
                    to_currency="INR", 
                    amount=Decimal(usd_amt), 
                    transaction_date=tx_date
                )

            # Resolve account ID
            from app.models import Account
            acct_id = self.db.execute(select(Account.account_id).where(Account.account_name == s.account_name)).scalar_one_or_none()
            if not acct_id:
                logger.error("Cannot promote: Account not found for name=%s", s.account_name)
                return # Or raise?

            # Insert into transaction_entries
            te = TransactionEntry(
                account_id=acct_id,
                currency=s.currency,
                transaction_date=s.transaction_date,
                transaction_amount=s.transaction_amount,
                usd_amount=usd_amt,
                inr_amount=inr_amt,
                category=category,
                sub_category=subcategory,
                description=s.description,
                short_description=short_description,
                role=role,
                sub_role=sub_role,
                segment=None,
                notes=None,
                processed_status=STATUS_PROCESSED,
            )
            self.db.add(te)

            # Insert into staging_archive
            arch = StagingArchive(
                transaction_staging_archive_id=s.transaction_staging_id,
                batch_id=s.batch_id,
                file_name=s.file_name,
                account_name=s.account_name,
                currency=s.currency,
                transaction_date=s.transaction_date,
                credit_debit=s.credit_debit,
                description=s.description,
                transaction_amount=s.transaction_amount,
                balance=s.balance,
                processed_status=STATUS_PROCESSED,
                prediction_percentage=Decimal(prediction_percentage),
            )
            self.db.add(arch)

            # Delete from staging
            self.db.delete(s)

            self.db.commit()
            logger.info("Moved transaction_staging_id=%s => transaction_entries + staging_archive", transaction_staging_id)

        except Exception:
            self.db.rollback()
            # best effort: mark error (row is still in staging if delete didn't happen)
            s2 = self.db.get(Staging, transaction_staging_id)
            if s2:
                s2.processed_status = STATUS_ERROR
                self.db.commit()
            logger.exception("Failed to move transaction_staging_id=%s", transaction_staging_id)
            raise


# ---- FastAPI wrapper (non-invasive) ----
def promote_staging_records(db, *, batch_id=None, file_name=None, account_name=None, include_statuses=None, limit=5000):
    """Wrapper used by FastAPI. Keeps existing CLI/service logic unchanged."""
    svc = None
    # If you have a class/service, use it; else call existing main function
    if 'StagingPromoter' in globals():
        svc = StagingPromoter(db)
        # Map include_statuses list to include_unresolved boolean
        include_unresolved = False
        if include_statuses:
             for s in include_statuses:
                 if s.upper() in ["MISSING", "MULTIPLE"]:
                     include_unresolved = True
                     break
        
        return svc.process(
            batch_id=batch_id, 
            file_name=file_name, 
            account_name=account_name, 
            include_unresolved=include_unresolved, 
            limit=limit
        )
    if 'promote' in globals():
        return promote(db, batch_id=batch_id, file_name=file_name, account_name=account_name, include_statuses=include_statuses, limit=limit)
    raise RuntimeError('No promote implementation found in app.promote_staging')
