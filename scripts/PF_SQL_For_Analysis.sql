-- Tables used for Income Expense Analysis
-- Data Tables
select * from transaction_staging;
select * from transaction_entries;
select * from transaction_staging_archive;
-- Config Tables
select * from account;
select * from category_mapping_config;
select * from acct_tran_desc_category_role_map_config;
SELECT * FROM exchange_rates;
SELECT * FROM acct_tdcrm_override_map_config;
-- Cleanup script
--Data
delete FROM transaction_staging;
delete FROM transaction_entries;
delete FROM transaction_staging_archive;
--Config
delete from account;
delete from category_mapping_config;
delete from acct_tran_desc_category_role_map_config;
delete from exchange_rates;
delete from acct_tdcrm_override_map_config;
commit;

-- Tables used for Holdings Analysis
-- Data Tables
select * from holdings_events;
select * from holdings_events_staging_archive;
select * from holdings_events_staging;
-- Config Tables
select * from holdings;
select * from holdings_type_class_event_config;
select * from holdings_type_config;
select * from holdings_class_config;
select * from holdings_events_config;
SELECT * FROM exchange_rates;

-- Cleanup Script
-- Data
delete from holdings_events;
delete from holdings_events_staging_archive;
delete from holdings_events_staging;
commit;
-- Config
delete from holdings;
delete from holdings_type_class_event_config;
delete from holdings_type_config;
delete from holdings_class_config;
delete from holdings_events_config;
commit;

-- Get the List of all tables
SELECT table_name
FROM information_schema.tables
WHERE table_schema NOT IN ('pg_catalog', 'information_schema')
  AND table_type = 'BASE TABLE';

-- Query to get all the Table-Columns of a schema
SELECT
    n.nspname   AS schema_name,
    c.relname   AS table_name,
    a.attnum    AS column_position,
    a.attname   AS column_name,
    pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type
FROM pg_catalog.pg_attribute a
JOIN pg_catalog.pg_class c
    ON a.attrelid = c.oid
JOIN pg_catalog.pg_namespace n
    ON c.relnamespace = n.oid
WHERE
    a.attnum > 0
    AND NOT a.attisdropped
    AND c.relkind = 'r'          -- regular tables
    and c.relname = 'holdings_type_class_event_config'
    AND n.nspname NOT IN ('pg_catalog', 'information_schema')
ORDER BY
    n.nspname,
    c.relname,
    a.attnum;