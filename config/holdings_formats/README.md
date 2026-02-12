# Holdings Events Formats

This directory contains configuration and documentation for Holdings Events import formats.

## Supported Formats

### 1. Currency-Based Sheets (New)
**ID:** `sheetname_currency_columns_account_xlsx_v1`
**Description:** Each sheet represents a currency. Columns represent Holdings.
- **Sheet Name**: Currency Code (e.g. `USD`, `INR`)
- **Column A**: `Date` (Event Date)
- **Column B**: `EVENT` (Event Name, e.g. `BALANCE_UPDATE`)
- **Other Columns**: Holding Names (e.g. `CHASE_CHK_1234`)
- **Values**: Numeric amount for the event.

**Example:**
| Date | EVENT | CHASE_CHK_1234 | CITIBANK_SAV_5678 |
|---|---|---|---|
| 2024-01-01 | BALANCE_UPDATE | 1000.00 | 5000.00 |

---

### 2. Holdings-Based Sheets (Legacy)
**ID:** `sheetname_holdings_columns_events_xlsx_v1`
**Description:** Each sheet represents a Holding. Columns represent Events.
- **Sheet Name**: Holding Name (e.g. `Apartment_NYC`)
- **Column**: `Date` (Event Date)
- **Column**: `CURRENCY` (Currency Code)
- **Other Columns**: Event Names (e.g. `MARKET_VALUE`, `RENTAL_INCOME`)

**Example:**
| Date | CURRENCY | MARKET_VALUE | RENTAL_INCOME |
|---|---|---|---|
| 2024-01-01 | USD | 500000 | 2000 |

## Usage
### CLI
```bash
python scripts/load_holdings_events_staging.py --file data.xlsx --format sheetname_currency_columns_account_xlsx_v1
```

### API
POST `/api/v1/holdings-staging/load?format_id=sheetname_currency_columns_account_xlsx_v1`
