# Personal Finance Management Tool

A comprehensive financial management application for tracking income, expenses, assets, and liabilities with powerful analytics and insights.

---

## Table of Contents

- [Overview](#overview)
- [Features](#features)
- [Setup Instructions](#setup-instructions)
- [Running the Application](#running-the-application)
- [UI Pages Reference](#ui-pages-reference)
- [Data Upload Workflows](#data-upload-workflows)
- [Architecture](#architecture)

---

## Overview

This Personal Finance Management Tool consists of two main modules:

### 1. **Income & Expense Analysis**
- Log all financial transactions
- Perform monthly analysis of income and expense patterns
- Classify transactions by type based on description patterns
- Generate comprehensive dashboards with insights into spending habits

### 2. **Asset & Liability Management**
- Track assets (Real Estate, Vehicles, Bank Accounts, Equity, Retirement, etc.)
- Monitor liabilities and their linkage to assets
- Upload and manage holdings data with configurable events
- Visualize net worth trends and asset performance over time

---

## Features

✅ **Transaction Management**: Automated categorization with rule-based classification  
✅ **Holdings Tracking**: Multi-class asset and liability management  
✅ **Dashboard Analytics**: YoY growth, MoM trends, and cumulative performance  
✅ **Flexible Data Upload**: Support for multiple file formats with validation  
✅ **Configuration Management**: Customizable rules, events, and account types  
✅ **Data Staging**: Review and validate data before promoting to production  

---

## Setup Instructions

### Prerequisites

- **Python 3.9+** with Conda
- **Node.js 18+** and npm
- **PostgreSQL 12+** (hosted externally or locally)
- **psycopg2** (PostgreSQL adapter for Python)

### 1. Clone the Repository

```bash
git clone <repository-url>
cd Personal_Finance
```

### 2. Backend Setup

#### Create Conda Environment

```bash
conda create -n personal_finance python=3.9
conda activate personal_finance
```

#### Install Python Dependencies

```bash
pip install fastapi uvicorn sqlalchemy pydantic python-dotenv pandas openpyxl psycopg2-binary
```

> **Note**: The application uses SQLAlchemy ORM, which is database-agnostic. While PostgreSQL is the primary database, the code is compatible with other databases (MySQL, SQLite) by changing the `DATABASE_URL` connection string.

### 3. Frontend Setup

Navigate to the UI directory and install dependencies:

```bash
cd ui/personal-finance-ui
npm install
cd ../..
```

### 4. Environment Configuration

Create a `.env` file in the project root (copy from `.env.example`):

```bash
cp .env.example .env
```

Edit `.env` and configure your PostgreSQL connection:

```env
PROJECT_SLUG=personal_finance
CONDA_ENV=personal_finance
API_HOST=127.0.0.1
API_PORT=8011
WEB_PORT=3011

# PostgreSQL Database Configuration
DB_HOST=localhost  # or your external PostgreSQL host
DB_PORT=5432
DB_NAME=Personal_Finance_Tracker
DB_USER=your_db_username
DB_PASSWORD=your_db_password

DATABASE_URL=postgresql+psycopg2://your_db_username:your_db_password@localhost:5432/Personal_Finance_Tracker
```

> **Important**: The `DATABASE_URL` should point to your PostgreSQL instance. If using an externally hosted PostgreSQL database, replace `localhost` with your database host address.

### 5. Initialize Database

Ensure your PostgreSQL database is created and accessible:

```bash
# Connect to PostgreSQL and create database (if not already created)
psql -U postgres
CREATE DATABASE Personal_Finance_Tracker;
\q
```
Recommended:
Use the scripts present in setup folder to create the schema and tables:
Schema_Accounts.sql
Schema_Holdings.sql

Optional:
Then initialize the schema by starting the FastAPI application (it will auto-create tables):

```bash
conda activate personal_finance
python -m app.api.main
```

---

## Running the Application

### Option 1: Using the Start Script (Recommended)

```bash
./startup_scripts/start_script.sh
```

This will:
- Activate the Conda environment
- Start the FastAPI backend on `http://localhost:8011`
- Start the Next.js frontend on `http://localhost:3011`
- Create log files in `data/logs/`

### Option 2: Manual Start

#### Start Backend

```bash
conda activate personal_finance
uvicorn app.api.main:app --host 127.0.0.1 --port 8011 --reload
```

#### Start Frontend (in a new terminal)

```bash
cd ui/personal-finance-ui
npm run dev -- --port 3011
```

### Stopping the Application

```bash
./startup_scripts/stop_script.sh
```

Or press `Ctrl+C` in the terminal where services are running.

### Checking Server Status

```bash
./startup_scripts/server_status.sh
```

This will show you the current status of the API and Web servers.

---

## UI Pages Reference

| **Page Name** | **Route** | **Purpose** |
|---------------|-----------|-------------|
| **Income Expense Insights** | `/dashboard` | Main dashboard showing income/expense trends, category breakdowns, and monthly analysis |
| **Net Worth YOY** | `/admin/networth` | Year-over-year net worth visualization and trends |
| **Assets Overview** | `/admin/holdings-dashboard` | Comprehensive view of all assets (Bank, Equity, Retirement, Real Estate, Vehicles) with performance metrics |
| **Income Expense Events** | `/admin/transaction-entries` | View and manage all income/expense transactions |
| **Holdings Events** | `/admin/holdings-events` | View and manage asset/liability events (purchases, sales, payments, etc.) |
| **Income Expense Staging** | `/admin/staging` | Upload and review income/expense data before promoting to production |
| **Holdings Staging** | `/admin/holdings-staging` | Upload and review holdings data before promoting to production |
| **Description Normalization** | `/admin/tools-normalizer` | Tool to normalize transaction descriptions for better categorization |
| **Income Expense Accounts** | `/admin/accounts` | Configure bank accounts and financial institutions for transactions |
| **Holdings Accounts** | `/admin/holdings` | Configure asset and liability accounts (properties, vehicles, investments) |
| **IE Categories** | `/admin/category-mappings` | Define income and expense categories |
| **IE Classification Rules** | `/admin/transaction-types` | Set up rules to auto-classify transactions based on description patterns |
| **IE Classification Exception** | `/admin/transaction-type-overrides` | Override automatic classification for specific transactions |
| **Exchange Rates** | `/admin/currency-converter` | Manage currency exchange rates for multi-currency support |
| **Holdings Types** | `/admin/holdings-types` | Define asset/liability types (ASSET, LIABILITY) |
| **Holding Classes** | `/admin/holdings-classes` | Define asset classes (REAL_ESTATE, VEHICLE, BANK, EQUITY, RETIREMENT, etc.) |
| **Holding Events** | `/admin/holdings-events-config` | Configure event types (COST_PRICE, DOWN_PAYMENT, PRINCIPAL_PAID, etc.) |
| **Holding Rules** | `/admin/holdings-rules` | Define valid combinations of Type + Class + Event |

---

## Data Upload Workflows

### For Initial Config and Data Uploads via CLI script, following the steps provided:
setup/Holdings_setup_script_config.sh
setup/IE_setup_script_config.sh

### Income & Expense Data Upload

1. **Navigate to**: Income Expense Staging (`/admin/staging`)
2. **Upload CSV/Excel**: Select your bank statement file
3. **Map Columns**: Ensure Date, Description, Amount columns are mapped correctly
4. **Review Staging**: Verify transactions are correctly parsed
5. **Promote**: Move validated data to production tables

### Holdings (Asset/Liability) Data Upload

#### Step 1: Configure Holdings Structure

Before uploading data, configure the following:

1. **Holdings Types** (`/admin/holdings-types`):
   - Define: `ASSET`, `LIABILITY`

2. **Holdings Classes** (`/admin/holdings-classes`):
   - Define classes like: `REAL_ESTATE`, `VEHICLE`, `BANK`, `EQUITY`, `RETIREMENT`, `STANDALONE_LIABILITY`

3. **Holdings Events** (`/admin/holdings-events-config`):
   - Define events like: `COST_PRICE`, `DOWN_PAYMENT`, `PRINCIPAL_PAID`, `INTEREST_PAID`, `MARKET_VALUE`, `BALANCE_UPDATE`, etc.

4. **Holdings Rules** (`/admin/holdings-rules`):
   - Define valid combinations, e.g.:
     - Type: `ASSET`, Class: `REAL_ESTATE`, Event: `COST_PRICE` ✅
     - Type: `ASSET`, Class: `BANK`, Event: `BALANCE_UPDATE` ✅
     - Type: `LIABILITY`, Class: `STANDALONE_LIABILITY`, Event: `OUTSTANDING_BALANCE` ✅

#### Step 2: Upload Holdings Data

1. **Navigate to**: Holdings Staging (`/admin/holdings-staging`)

2. **Choose Upload Format**:
   - **Format 1**: Wide format (one row per holding with multiple event columns)
   - **Format 2**: Long format (one row per event)

3. **Upload File**: Select your Excel/CSV file with holdings data

4. **Review Staging Data**:
   - Verify all holdings are correctly parsed
   - Check that Type, Class, and Event combinations are valid per your rules
   - Ensure dates and amounts are correct

5. **Promote or Truncate**:
   - **Promote**: Move staging data to production
   - **Truncate & Reload**: Clear existing data and upload fresh dataset

#### Data Update Behavior

- **Re-uploading with Updated Data**: If you upload a file with the same holding but updated values, the existing entry will be **overwritten**
- **Truncate Option**: Use this to completely clear all holdings data before uploading a fresh dataset

---

## Architecture

### Backend (FastAPI + SQLAlchemy)

```
app/
├── api/
│   ├── main.py              # FastAPI application entry point
│   └── routers/             # API route handlers
├── models.py                # SQLAlchemy database models
├── schemas/                 # Pydantic schemas for validation
└── services/                # Business logic layer
```

### Frontend (Next.js + React)

```
ui/personal-finance-ui/
├── src/
│   ├── app/
│   │   ├── dashboard/       # Income/Expense dashboard
│   │   └── admin/           # Admin pages for configuration
│   ├── components/          # Reusable UI components
│   └── lib/                 # Utilities and API clients
```

### Database (PostgreSQL)

The application uses **PostgreSQL** as the primary database (can be hosted externally or locally). Thanks to SQLAlchemy ORM, the code is database-agnostic and can work with other databases by changing the connection string.

**Schema Overview**:
- **Transactions**: Income and expense records
- **Holdings**: Asset and liability accounts
- **Events**: Time-series data for holdings (purchases, payments, valuations)
- **Configuration**: Rules, mappings, and account definitions
- **Staging Tables**: Temporary tables for data validation before promotion

---

## Key Concepts

### Transaction Classification

Transactions are automatically classified using:
1. **Transaction Types**: Pattern-matching rules based on description
2. **Category Mappings**: Grouping of transaction types into categories
3. **Overrides**: Manual exceptions for specific transactions

### Holdings Events

Each holding (asset/liability) has a timeline of events:
- **COST_PRICE**: Initial purchase price
- **DOWN_PAYMENT**: Upfront payment
- **MARKET_VALUE**: Current valuation
- **PRINCIPAL_PAID**: Loan principal payments
- **INTEREST_PAID**: Interest payments
- **BALANCE_UPDATE**: Account balance snapshots

### Staging Workflow

All data uploads go through a staging area:
1. Upload → Staging Table
2. Review & Validate
3. Promote → Production Table

This prevents accidental data corruption and allows for validation.

---

## Troubleshooting

### Backend won't start
- Ensure Conda environment is activated: `conda activate personal_finance`
- Check if port 8011 is already in use: `lsof -i :8011`
- Review logs: `tail -f data/logs/api.log`

### Frontend won't start
- Ensure dependencies are installed: `cd ui/personal-finance-ui && npm install`
- Check if port 3011 is in use: `lsof -i :3011`
- Review logs: `tail -f data/logs/web.log`

### Database errors
- **Connection refused**: Verify PostgreSQL is running and accessible
  ```bash
  psql -U your_db_username -d Personal_Finance_Tracker -h localhost
  ```
- **Authentication failed**: Check `DB_USER` and `DB_PASSWORD` in `.env`
- **Database does not exist**: Create the database first (see Setup Step 5)
- **Schema issues**: Check if tables are created; restart backend to auto-create
- **External PostgreSQL**: Ensure firewall rules allow connection from your application server

---

## License

[Specify your license here]

## Support

For issues or questions, please open an issue in the repository.
