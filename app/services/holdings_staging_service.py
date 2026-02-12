import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.models import HoldingsEventsStaging
from app.api.schemas.holdings_staging import UploadResult
from datetime import datetime
from decimal import Decimal
import traceback
import math

def process_holdings_events_upload(db: Session, file_obj, format_id: str, dry_run: bool = False) -> UploadResult:
    supported_formats = {
        'sheetname_holdings_columns_events_xlsx_v1',
        'sheetname_currency_columns_account_xlsx_v1'
    }
    
    if format_id not in supported_formats:
        raise ValueError(f"Unsupported format_id: {format_id}")

    # Read all sheets from Excel
    try:
        xls = pd.read_excel(file_obj, sheet_name=None, engine='openpyxl')
    except Exception as e:
        return UploadResult(inserted_count=0, error_count=1, errors=[f"Failed to read Excel file: {str(e)}"])

    inserted_count = 0
    error_count = 0
    errors = []

    for sheet_name, df in xls.items():
        sheet_clean = sheet_name.strip()
        # Clean columns: strip whitespace
        df.columns = [str(c).strip() for c in df.columns]

        if format_id == 'sheetname_holdings_columns_events_xlsx_v1':
            # Logic 1: Sheet=Holding, Cols=Events
            holdings_name = sheet_clean
            
            # Identify columns
            date_col = next((c for c in df.columns if c.upper() == 'DATE'), None)
            curr_col = next((c for c in df.columns if c.upper() == 'CURRENCY'), None)
            desc_col = next((c for c in df.columns if c.upper() in ('DESCRIPTION', 'DESC')), None)

            if not date_col or not curr_col:
                errors.append(f"Sheet '{sheet_name}': Missing 'Date' or 'CURRENCY' column. Skipping.")
                error_count += 1 
                continue
                
            reserved = {date_col, curr_col}
            if desc_col: reserved.add(desc_col)
            event_cols = [c for c in df.columns if c not in reserved and not c.startswith('Unnamed')]

            # Validate Holding Exists
            try:
                _validate_holdings_exist(db, {holdings_name})
            except ValueError as ve:
                errors.append(str(ve))
                error_count += 1
                continue

            records = df.to_dict('records')
            for idx, row in enumerate(records):
                row_idx = idx + 2
                
                # Parse Date
                event_date, date_err = _parse_date(row[date_col])
                # Parse Currency
                input_currency = str(row[curr_col]).strip() if not pd.isna(row[curr_col]) else ""
                curr_err = "Currency is empty" if not input_currency else None
                # Description
                description = str(row[desc_col]).strip() if desc_col and not pd.isna(row[desc_col]) else None

                for event_name in event_cols:
                    raw_val = row.get(event_name)
                    if pd.isna(raw_val) or str(raw_val).strip() == '': continue
                    
                    staging = HoldingsEventsStaging(
                        holdings_name=holdings_name,
                        holdings_events_name=event_name,
                        event_date=event_date,
                        input_currency=input_currency,
                        description=description,
                        status='PENDING',
                        notes=None
                    )
                    
                    row_errors = []
                    if date_err: row_errors.append(date_err)
                    if curr_err: row_errors.append(curr_err)
                    
                    try:
                        if isinstance(raw_val, (int, float)):
                            staging.input_amount = Decimal(str(raw_val))
                        else:
                            val_str = str(raw_val).strip().replace(',', '')
                            if not val_str:
                                continue
                            staging.input_amount = Decimal(val_str)
                    except Exception as e:
                        row_errors.append(f"Invalid amount '{raw_val}': {str(e)}")

                    if row_errors:
                        staging.status = 'ERROR'
                        staging.notes = "; ".join(row_errors)
                        error_count += 1
                        if len(errors) < 10: errors.append(f"Sheet {sheet_name} Row {row_idx} Event {event_name}: {staging.notes}")
                    else:
                        inserted_count += 1
                    db.add(staging)

        elif format_id == 'sheetname_currency_columns_account_xlsx_v1':
            # Logic 2: Sheet=Currency, Col A=Date, Col B=Event, Cols C...=Holdings
            input_currency = sheet_clean
            
            # Identify columns based on position? Or mandatory names?
            # Prompt: "Column A -> Date", "Column B -> EVENT", "Column C onwards -> Holdings Names"
            # Since pandas reads headers, Row 1 is header.
            # Implies header names are: "Date", "EVENT", "HoldingA", "HoldingB"...
            
            # Let's verify mandatory "DATE" and "EVENT" exist.
            date_col = next((c for c in df.columns if c.upper() == 'DATE'), None)
            event_name_col = next((c for c in df.columns if c.upper() == 'EVENT'), None)
            
            if not date_col or not event_name_col:
                 errors.append(f"Sheet '{sheet_name}': Missing 'Date' or 'EVENT' column. Skipping.")
                 error_count += 1
                 continue
            
            # Holdings columns are everything else
            # (Prompt mentions 'description' is optional, check for it)
            desc_col = next((c for c in df.columns if c.upper() in ('DESCRIPTION', 'DESC')), None)
            
            reserved = {date_col, event_name_col}
            if desc_col: reserved.add(desc_col)
            
            holding_cols = [c for c in df.columns if c not in reserved and not c.startswith('Unnamed')]
            
            # Validate Holdings Exist
            try:
                _validate_holdings_exist(db, set(holding_cols))
            except ValueError as ve:
                errors.append(str(ve))
                error_count += 1
                continue

            records = df.to_dict('records')
            for idx, row in enumerate(records):
                row_idx = idx + 2
                
                # Parse Date
                event_date, date_err = _parse_date(row[date_col])
                # Event Name
                event_name = str(row[event_name_col]).strip() if not pd.isna(row[event_name_col]) else ""
                event_err = "Event is empty" if not event_name else None
                # Currency check (from sheet name, validation only if empty?)
                curr_err = "Currency (Sheet Name) is empty" if not input_currency else None
                
                description = str(row[desc_col]).strip() if desc_col and not pd.isna(row[desc_col]) else None

                for h_name in holding_cols:
                    raw_val = row.get(h_name)
                    if pd.isna(raw_val) or str(raw_val).strip() == '': continue
                    
                    staging = HoldingsEventsStaging(
                        holdings_name=h_name,
                        holdings_events_name=event_name,
                        event_date=event_date,
                        input_currency=input_currency,
                        description=description,
                        status='PENDING',
                        notes=None
                    )
                    
                    row_errors = []
                    if date_err: row_errors.append(date_err)
                    if event_err: row_errors.append(event_err)
                    if curr_err: row_errors.append(curr_err)
                    
                    try:
                        if isinstance(raw_val, (int, float)):
                            staging.input_amount = Decimal(str(raw_val))
                        else:
                            val_str = str(raw_val).strip().replace(',', '')
                            if not val_str:
                                # Should have been caught by continue above, but safety check
                                continue
                            staging.input_amount = Decimal(val_str)
                    except Exception as e:
                        row_errors.append(f"Invalid amount '{raw_val}': {str(e)}")

                    if row_errors:
                        staging.status = 'ERROR'
                        staging.notes = "; ".join(row_errors)
                        error_count += 1
                        if len(errors) < 10: errors.append(f"Sheet {sheet_name} Row {row_idx} Holding {h_name}: {staging.notes}")
                    else:
                        inserted_count += 1

                    db.add(staging)




    try:
        if dry_run:
            db.rollback() 
        else:
            db.commit()
    except Exception as e:
        db.rollback()
        raise e
        
    return UploadResult(inserted_count=inserted_count, error_count=error_count, errors=errors)

def _parse_date(raw_date):
    if pd.isna(raw_date):
        return None, "Date is empty"
    try:
        return pd.to_datetime(raw_date).date(), None
    except:
        return None, f"Invalid date: {raw_date}"

def _validate_holdings_exist(db: Session, holdings_names: set[str]):
    from app.models import Holding
    if not holdings_names: return
    
    existing = db.query(Holding.holdings_name).filter(Holding.holdings_name.in_(holdings_names)).all()
    existing_set = {r[0] for r in existing}
    
    missing = holdings_names - existing_set
    if missing:
        missing_list = sorted(list(missing))
        msg = ", ".join(missing_list[:5])
        if len(missing) > 5: msg += f" and {len(missing)-5} others"
        raise ValueError(f"Holdings not found in master definition: {msg}. Please create them first.")

