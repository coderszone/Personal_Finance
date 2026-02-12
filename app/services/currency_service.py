from __future__ import annotations

import csv
import logging
import io
from datetime import datetime, date
from decimal import Decimal
from typing import Optional, List

from sqlalchemy import select, and_
from sqlalchemy.orm import Session

from app.models import ExchangeRate

logger = logging.getLogger(__name__)

class CurrencyService:
    def __init__(self, db: Session):
        self.db = db

    def _normalize_date(self, date_str: str) -> date:
        """
        Parses date string (MM/DD/YYYY or MM/DD/YY) and returns date object.
        """
        try:
            # Try 4-digit year first (MM/DD/YYYY)
            dt = datetime.strptime(date_str.strip(), "%m/%d/%Y").date()
            return dt
        except ValueError:
            try:
                # Fallback to 2-digit year (MM/DD/YY)
                dt = datetime.strptime(date_str.strip(), "%m/%d/%y").date()
                return dt
            except ValueError:
                raise ValueError(f"Invalid date format '{date_str}'. Expected MM/DD/YYYY or MM/DD/YY.")

    def process_upload(
        self,
        *,
        file_content: bytes,
        from_currency: str,
        to_currency: str,
        create_flip: bool = False
    ) -> int:
        """
        Reads CSV and creates ExchangeRate records.
        CSV columns: Date, Price
        """
        decoded = file_content.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(decoded))
        
        # Verify headers
        if not reader.fieldnames:
             raise ValueError("Empty CSV")
        
        # We expect "Date" and "Price"
        # Case insensitive header matching
        headers_map = {h.lower(): h for h in reader.fieldnames}
        if "date" not in headers_map or "price" not in headers_map:
             raise ValueError("CSV must contain 'Date' and 'Price' columns.")
             
        date_col = headers_map["date"]
        price_col = headers_map["price"]
        
        from_curr = from_currency.strip().upper()
        to_curr = to_currency.strip().upper()
        
        count = 0
        
        for row in reader:
            d_str = row[date_col]
            p_str = row[price_col]
            
            if not d_str or not p_str:
                continue
                
            date_val = self._normalize_date(d_str)
            
            try:
                price = Decimal(p_str)
            except:
                logger.warning(f"Skipping row with invalid price: {p_str}")
                continue
            
            self._upsert(date_val, from_curr, to_curr, price)
            count += 1
            
            # 2. Flip Record
            if create_flip and price != 0:
                inv_price = (Decimal(1) / price).quantize(Decimal("0.0001"))
                self._upsert(date_val, to_curr, from_curr, inv_price)
                count += 1
                
        self.db.commit()
        return count

    def _upsert(self, date_val: date, from_c: str, to_c: str, factor: Decimal):
        # Check for existing record for the exact date
        # Note: If we want to upsert "for the month", we should check extract(month/year).
        # But if we support multiple entries in a month (e.g. daily), we should strict match date.
        # User said "Insert value is part of CSV". If CSV has multiple dates in month, we probably want multiple records?
        # But convert_currency_for_MMYY implies monthly resolution.
        # I'll stick to exact date upsert for now to respect "part of CSV".
        
        existing = self.db.scalar(
            select(ExchangeRate).where(
                and_(
                    ExchangeRate.rate_period == date_val,
                    ExchangeRate.from_currency == from_c,
                    ExchangeRate.to_currency == to_c
                )
            )
        )
        if existing:
            existing.conversion_factor = factor
            existing.last_updated_dttm = datetime.utcnow()
        else:
            new_rec = ExchangeRate(
                rate_period=date_val,
                from_currency=from_c,
                to_currency=to_c,
                conversion_factor=factor
            )
            self.db.add(new_rec)

    def convert_currency_for_MMYY(
        self,
        *,
        from_currency: str,
        to_currency: str,
        amount: Decimal,
        transaction_date: date | str
    ) -> int:
        """
        Multiplies amount by conversion factor. Returns integer.
        Fetches the conversion factor for the month/year of the transaction.
        If multiple exist, it picks the latest one by date.
        """
        if isinstance(transaction_date, str):
            try:
                dt = datetime.strptime(transaction_date, "%m/%d/%Y").date()
            except:
                try:
                    dt = datetime.strptime(transaction_date, "%Y-%m-%d").date()
                except:
                     raise ValueError(f"Unknown date format: {transaction_date}")
            trans_date = dt
        elif isinstance(transaction_date, date):
            trans_date = transaction_date
        else:
             raise ValueError("Invalid transaction_date type")
             
        from_c = from_currency.strip().upper()
        to_c = to_currency.strip().upper()
        
        from sqlalchemy import extract
        
        # Find factor for the specific month/year
        # Order by for_month_year desc to get the latest date in that month if multiple exist
        factor = self.db.scalar(
            select(ExchangeRate.conversion_factor).where(
                and_(
                    extract('year', ExchangeRate.rate_period) == trans_date.year,
                    extract('month', ExchangeRate.rate_period) == trans_date.month,
                    ExchangeRate.from_currency == from_c,
                    ExchangeRate.to_currency == to_c
                )
            ).order_by(ExchangeRate.rate_period.desc()).limit(1)
        )
        
        if factor is None:
            logger.warning(f"No conversion found for {from_c}->{to_c} on {trans_date.strftime('%Y-%m')}")
            return 0 
            
        result = amount * factor
        return int(result)
