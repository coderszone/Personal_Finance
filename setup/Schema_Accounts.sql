/* =========================================================
   Personal Finance Tracker - PostgreSQL DDL
   Creates:
     - Database: Personal_Finance_Tracker
     - Tables + PK / UK / FK constraints per your spec

   HOW TO RUN
   1) Run the "CREATE DATABASE" part from a connection to the postgres admin DB
      (e.g., in psql: \c postgres)
   2) Then connect to the new DB and run the rest
      (e.g., \c "Personal_Finance_Tracker")
   ========================================================= */
CREATE ROLE usr_db_pft
WITH
    LOGIN
    PASSWORD 'password1';

/* ----------------------------
   PART A: Create Database
   ---------------------------- */
CREATE DATABASE "Personal_Finance_Tracker"
  WITH
  OWNER = usr_db_pft
  ENCODING = 'UTF8'
  LC_COLLATE = 'en_US.UTF-8'
  LC_CTYPE = 'en_US.UTF-8'
  TEMPLATE = template0;

/* =========================================================
   PART B: Connect to Personal_Finance_Tracker, then run below
   ========================================================= */

/* Optional: keep all objects in a dedicated schema */
/* CREATE SCHEMA IF NOT EXISTS finance;
SET search_path TO finance; */

/* ----------------------------
   Table 1: Account  (create early due to FK dependencies)
   ---------------------------- */
CREATE TABLE IF NOT EXISTS account (
  account_id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  account_name         VARCHAR(255) NOT NULL,
  bank_name            VARCHAR(255),
  account_type         VARCHAR(100),
  account_number       VARCHAR(255) NOT NULL,
  open_date            DATE,
  active               VARCHAR(20),
  location             VARCHAR(255),
  currency             VARCHAR(10),
  close_date           DATE,
  notes                VARCHAR(2000),
  created_dttm         TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm    TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_account_account_name   UNIQUE (account_name),
  CONSTRAINT uq_account_account_number UNIQUE (account_number)
);

/* ----------------------------
   Table 2: transaction_staging
   ---------------------------- */
CREATE TABLE IF NOT EXISTS transaction_staging (
  transaction_staging_id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  batch_id             BIGINT,
  file_name            VARCHAR(500),
  account_name         VARCHAR(255),
  currency             VARCHAR(10),
  transaction_date     DATE,
  credit_debit         VARCHAR(20),
  description          VARCHAR(255),
  transaction_amount   NUMERIC(18, 2),
  balance              NUMERIC(18, 2),
  processed_status     VARCHAR(50),
  prediction_percentage NUMERIC(18, 2),
  created_dttm         TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm    TIMESTAMP NOT NULL DEFAULT NOW()
);


/* ----------------------------
   Table 3: category_mapping_Config
   ---------------------------- */
CREATE TABLE IF NOT EXISTS category_mapping_Config (
  category_mapping_Config_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  category             VARCHAR(255) NOT NULL,
  subcategory          VARCHAR(255) NOT NULL,
  role                 VARCHAR(255),
  sub_role             VARCHAR(255),
  active               VARCHAR(20) DEFAULT 'Y',
  notes                VARCHAR(2000),
  created_dttm         TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm    TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT uq_category_mapping UNIQUE (category, subcategory)
);



/* ----------------------------
   Table 4: exchange_rates
   ---------------------------- */
CREATE TABLE IF NOT EXISTS exchange_rates (
  exchange_rates_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  rate_period             DATE,
  from_currency           VARCHAR(10),
  to_currency             VARCHAR(10),
  conversion_factor       NUMERIC(18, 8),
  created_dttm            TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm       TIMESTAMP NOT NULL DEFAULT NOW()
);

ALTER TABLE exchange_rates
ADD CONSTRAINT uq_exchange_rates_period_currency_pair
UNIQUE (rate_period, from_currency, to_currency);


/* ----------------------------
   Table 5: Acct_Tran_Desc_Category_role_Map_config
   ---------------------------- */
CREATE TABLE IF NOT EXISTS Acct_Tran_Desc_Category_role_Map_config (
  Acct_Tran_Desc_Category_role_Map_config_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  account_id           BIGINT,
  category               VARCHAR(255),
  subcategory            VARCHAR(255),
  role                   VARCHAR(255),
  sub_role               VARCHAR(255),
  description            VARCHAR(2000),
  short_description      VARCHAR(2000),
  notes                  VARCHAR(2000),
  created_dttm           TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm      TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT fk_Acct_tdcr_Map_config_account
    FOREIGN KEY (account_id)
    REFERENCES account (account_id)
    ON UPDATE CASCADE
    ON DELETE RESTRICT
);

ALTER TABLE Acct_Tran_Desc_Category_role_Map_config
ADD CONSTRAINT uq_Acct_tdcr_Map_config_account_desc
UNIQUE (
  account_id,
  description,
  short_description,
  category,
  subcategory
);

ALTER TABLE Acct_Tran_Desc_Category_role_Map_config
ADD CONSTRAINT fk_acct_tdcrm_config_category_mapping
FOREIGN KEY (category, subcategory)
REFERENCES category_mapping_Config (category, subcategory)
ON UPDATE CASCADE
ON DELETE RESTRICT;

/* ----------------------------
   Table 6: Acct_TDCRM_Override_Map_config
   ---------------------------- */
CREATE TABLE IF NOT EXISTS Acct_TDCRM_Override_Map_config (
  Acct_TDCRM_Override_Map_config_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  transaction_date       DATE NOT NULL,
  account_id           BIGINT,
  category               VARCHAR(255),
  subcategory            VARCHAR(255),
  role                   VARCHAR(255),
  sub_role               VARCHAR(255),
  description            VARCHAR(2000),
  short_description      VARCHAR(2000),
  notes                  VARCHAR(2000),
  created_dttm           TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm      TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT fk_Acct_TDCRM_Override_account
    FOREIGN KEY (account_id)
    REFERENCES account (account_id)
    ON UPDATE CASCADE
    ON DELETE RESTRICT
);

ALTER TABLE Acct_TDCRM_Override_Map_config
ADD CONSTRAINT uq_Acct_TDCRM_Override_account_desc
UNIQUE (
  account_id,
  description,
  short_description,
  category,
  subcategory
);

/* ----------------------------
   Table 7: transaction_entries
   ---------------------------- */
CREATE TABLE IF NOT EXISTS transaction_entries (
  transaction_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  account_id           BIGINT,
  transaction_date     DATE,
  currency             VARCHAR(10),
  transaction_amount   NUMERIC(18, 2),
  USD_amount           NUMERIC(18, 2),
  INR_amount           NUMERIC(18, 2),
  category             VARCHAR(255),
  sub_category         VARCHAR(255),
  role                 VARCHAR(255),
  sub_role             VARCHAR(255),
  description          VARCHAR(255),
  short_description    VARCHAR(255),
  segment              VARCHAR(255),
  notes                VARCHAR(2000),
  processed_status     VARCHAR(50),
  created_dttm         TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm    TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT fk_transaction_entries_account
    FOREIGN KEY (account_id)
    REFERENCES account (account_id)
    ON UPDATE CASCADE
    ON DELETE RESTRICT
);


/* ----------------------------
   Table 8: transaction_staging_archive
   ---------------------------- */
CREATE TABLE IF NOT EXISTS transaction_staging_archive (
  transaction_staging_archive_id           BIGINT,
  batch_id             BIGINT,
  file_name            VARCHAR(500),
  account_name              VARCHAR(255),
  currency             VARCHAR(10),
  transaction_date     DATE,
  credit_debit         VARCHAR(20),
  description          VARCHAR(255),
  transaction_amount   NUMERIC(18, 2),
  balance              NUMERIC(18, 2),
  processed_status     VARCHAR(50),
  prediction_percentage NUMERIC(18, 2),
  created_dttm         TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm    TIMESTAMP NOT NULL DEFAULT NOW()
);



/* ----------------------------
   Helpful indexes (optional but recommended)
   ---------------------------- */
CREATE INDEX IF NOT EXISTS idx_txn_entries_account_date
  ON transaction_entries (account_id, transaction_date);

/* Giving the user access */
-- Allow the role to connect
GRANT CONNECT ON DATABASE "Personal_Finance_Tracker" TO usr_db_pft;

-- After connecting to the DB:
-- \c "Personal_Finance_Tracker"

-- If you are using public schema (your current script does):
GRANT USAGE ON SCHEMA public TO usr_db_pft;
GRANT CREATE ON SCHEMA public TO usr_db_pft;

-- Access to existing tables/sequences
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO usr_db_pft;
GRANT USAGE, SELECT, UPDATE ON ALL SEQUENCES IN SCHEMA public TO usr_db_pft;

-- Make it default for future tables/sequences too
ALTER DEFAULT PRIVILEGES IN SCHEMA public
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO usr_db_pft;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO usr_db_pft;

/* Create this trigger for updating last_updated_dttm */

CREATE OR REPLACE FUNCTION set_last_updated_dttm()
RETURNS TRIGGER AS $$
BEGIN
  NEW.last_updated_dttm = NOW();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
  r RECORD;
BEGIN
  FOR r IN
    SELECT table_schema, table_name
    FROM information_schema.columns
    WHERE column_name = 'last_updated_dttm'
      AND table_schema IN ('public')
  LOOP
    EXECUTE format('
      DROP TRIGGER IF EXISTS trg_%I_last_updated ON %I.%I;
      CREATE TRIGGER trg_%I_last_updated
      BEFORE UPDATE ON %I.%I
      FOR EACH ROW
      EXECUTE FUNCTION set_last_updated_dttm();',
      r.table_name, r.table_schema, r.table_name,
      r.table_name, r.table_schema, r.table_name
    );
  END LOOP;
END $$;


ALTER DEFAULT PRIVILEGES FOR ROLE usr_db_pft IN SCHEMA public
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO usr_db_pft;

ALTER DEFAULT PRIVILEGES FOR ROLE usr_db_pft IN SCHEMA public
GRANT USAGE, SELECT, UPDATE ON SEQUENCES TO usr_db_pft;

;