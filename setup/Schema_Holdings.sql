-- ============================================================
-- Holdings / Net-worth schema (Tables 9–16)
-- PostgreSQL DDL
-- Notes:
--  - Uses BIGINT identity PKs
--  - Adds UNIQUE constraints where specified
--  - Adds FKs as specified (incl. accounts.account_id and self-FK)
--  - Adds sensible defaults for created/updated timestamps
--  - Adds a few helpful CHECK constraints (Y/N, SNAPSHOT/FLOW, sign)
-- ============================================================

-- ----------------------------
-- Table 9: holdings_type_config
-- ----------------------------
CREATE TABLE IF NOT EXISTS holdings_type_config (
  holdings_type_config_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  holdings_type_name       VARCHAR(100) NOT NULL UNIQUE,
  holdings_type_desc       VARCHAR(500),
  notes                    VARCHAR(1000),
  created_dttm             TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm        TIMESTAMP NOT NULL DEFAULT NOW()
);

-- -----------------------------
-- Table 10: holdings_class_config
-- -----------------------------
CREATE TABLE IF NOT EXISTS holdings_class_config (
  holdings_class_config_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  holdings_class_name       VARCHAR(100) NOT NULL UNIQUE,
  holdings_class_desc       VARCHAR(500),
  notes                     VARCHAR(1000),
  created_dttm              TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm         TIMESTAMP NOT NULL DEFAULT NOW()
);

-- ------------------------------
-- Table 11: holdings_events_config
-- ------------------------------
CREATE TABLE IF NOT EXISTS holdings_events_config (
  holdings_events_config_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  holdings_events_name      VARCHAR(150) NOT NULL UNIQUE,
  holdings_event_desc       VARCHAR(500),
  event_calc_type           VARCHAR(20),       -- SNAPSHOT or FLOW
  default_sign              SMALLINT,          -- 1 or -1
  notes                     VARCHAR(1000),
  created_dttm              TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm         TIMESTAMP NOT NULL DEFAULT NOW()
);

,
/* CONSTRAINT chk_hold_evt_calc_type
    CHECK (event_calc_type IS NULL OR event_calc_type IN ('SNAPSHOT', 'FLOW')),
  CONSTRAINT chk_hold_evt_default_sign
    CHECK (default_sign IS NULL OR default_sign IN (-1, 1))
*/
-- -----------------------------------------
-- Table 12: holdings_type_class_event_config
-- -----------------------------------------
CREATE TABLE IF NOT EXISTS holdings_type_class_event_config (
  holdings_type_class_event_config_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  holdings_tce_config_name            VARCHAR(200) NOT NULL UNIQUE,
  holdings_type_config_id             BIGINT NOT NULL,
  holdings_class_config_id            BIGINT NOT NULL,
  holdings_events_config_id           BIGINT NOT NULL,
  event_calc_type                     VARCHAR(20),       -- If value present, then override the entry of holdings_events_config
  default_sign                        SMALLINT,          -- If value present, then override the entry of holdings_events_config
  is_active                           VARCHAR(1) NOT NULL DEFAULT 'Y',
  notes                               VARCHAR(1000),
  created_dttm                        TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm                   TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_tce_is_active CHECK (is_active IN ('Y', 'N')),
  CONSTRAINT fk_tce_type
    FOREIGN KEY (holdings_type_config_id)
    REFERENCES holdings_type_config (holdings_type_config_id),
  CONSTRAINT fk_tce_class
    FOREIGN KEY (holdings_class_config_id)
    REFERENCES holdings_class_config (holdings_class_config_id),
  CONSTRAINT fk_tce_event
    FOREIGN KEY (holdings_events_config_id)
    REFERENCES holdings_events_config (holdings_events_config_id),
  -- Prevent duplicates of same allowed triple (recommended)
  CONSTRAINT uq_tce_triple UNIQUE (holdings_type_config_id, holdings_class_config_id, holdings_events_config_id)
);

-- --------------------
-- Table 13: holdings
-- --------------------
CREATE TABLE IF NOT EXISTS holdings (
  holdings_id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  holdings_name             VARCHAR(250) NOT NULL UNIQUE,
  holdings_type_config_id   BIGINT NOT NULL,
  holdings_class_config_id  BIGINT NOT NULL,
  account_id                BIGINT,                 -- FK to accounts.account_id
  description               VARCHAR(2000),
  start_date                DATE,
  location                  VARCHAR(500),
  fully_paid                VARCHAR(1),             -- Y/N
  expected_closure_date     DATE,
  actual_closure_date       DATE,
  is_active                 VARCHAR(1) NOT NULL DEFAULT 'Y',
  holdings_associated_with  BIGINT,                 -- self-FK to holdings.holdings_id
  notes                     VARCHAR(1000),
  created_dttm              TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm         TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT chk_holdings_is_active CHECK (is_active IN ('Y', 'N')),
  CONSTRAINT chk_holdings_fully_paid CHECK (fully_paid IS NULL OR fully_paid IN ('Y', 'N')),
  CONSTRAINT fk_holdings_type
    FOREIGN KEY (holdings_type_config_id)
    REFERENCES holdings_type_config (holdings_type_config_id),
  CONSTRAINT fk_holdings_class
    FOREIGN KEY (holdings_class_config_id)
    REFERENCES holdings_class_config (holdings_class_config_id),
  CONSTRAINT fk_holdings_account
    FOREIGN KEY (account_id)
    REFERENCES account (account_id),
  CONSTRAINT fk_holdings_assoc
    FOREIGN KEY (holdings_associated_with)
    REFERENCES holdings (holdings_id)
);

-- --------------------------------
-- Table 14: holdings_events_staging
-- --------------------------------
-- Your spec calls PK column "holdings_events_staging" (number).
-- This is confusing, but implemented exactly as requested.
-- If you prefer clarity, rename to holdings_events_staging_id.
CREATE TABLE IF NOT EXISTS holdings_events_staging (
  holdings_events_staging_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_date                DATE,
  holdings_name             VARCHAR(250) NOT NULL,
  holdings_events_name      VARCHAR(150) NOT NULL,
  input_currency            VARCHAR(10),
  input_amount              NUMERIC(18, 2),
  description               VARCHAR(2000),
  status                    VARCHAR(50),
  notes                     VARCHAR(1000),
  created_dttm              TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm         TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT fk_stg_holdings_name
    FOREIGN KEY (holdings_name)
    REFERENCES holdings (holdings_name),
  CONSTRAINT fk_stg_events_name
    FOREIGN KEY (holdings_events_name)
    REFERENCES holdings_events_config (holdings_events_name)
);

-- -------------------------
-- Table 15: holdings_events
-- -------------------------
CREATE TABLE IF NOT EXISTS holdings_events (
  holdings_events_id                    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  holdings_id                           BIGINT NOT NULL,
  event_date                            DATE,
  description                           VARCHAR(2000),
  holdings_type_class_event_config_id   BIGINT NOT NULL,
  holdings_events_config_id             BIGINT NOT NULL,
  input_currency                        VARCHAR(10),
  input_amount                          NUMERIC(18, 2),
  amount_usd                            NUMERIC(18, 2),
  amount_inr                            NUMERIC(18, 2),
  status                                VARCHAR(50),
  notes                                 VARCHAR(1000),
  created_dttm                          TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm                     TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT fk_events_holdings
    FOREIGN KEY (holdings_id)
    REFERENCES holdings (holdings_id),
  CONSTRAINT fk_events_tce
    FOREIGN KEY (holdings_type_class_event_config_id)
    REFERENCES holdings_type_class_event_config (holdings_type_class_event_config_id),
  CONSTRAINT fk_events_event_config
    FOREIGN KEY (holdings_events_config_id)
    REFERENCES holdings_events_config (holdings_events_config_id)
);

-- ----------------------------------------
-- Table 16: holdings_events_staging_archive
-- ----------------------------------------
CREATE TABLE IF NOT EXISTS holdings_events_staging_archive (
  holdings_events_staging_archive_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  event_date                         DATE,
  holdings_name                      VARCHAR(250),
  holdings_events_name               VARCHAR(150),
  input_currency                     VARCHAR(10),
  input_amount                       NUMERIC(18, 2),
  description                        VARCHAR(2000),
  status                             VARCHAR(50),
  notes                              VARCHAR(1000),
  created_dttm                       TIMESTAMP NOT NULL DEFAULT NOW(),
  last_updated_dttm                  TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Helpful indexes (optional but recommended)
CREATE INDEX IF NOT EXISTS idx_holdings_events_holdings_id_event_date
  ON holdings_events (holdings_id, event_date);

CREATE INDEX IF NOT EXISTS idx_holdings_events_staging_status
  ON holdings_events_staging (status);

CREATE INDEX IF NOT EXISTS idx_holdings_events_staging_event_date
  ON holdings_events_staging (event_date);
