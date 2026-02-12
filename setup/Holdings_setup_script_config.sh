#######################################################################################################################
/*
Please use the following commands to load the holdings configuration and data. Please make sure to run the commands in order. You can add "--dry-run" at the end of the command to check the records that will be inserted/updated without actually making changes to the database.
*/
#######################################################################################################################

### Option-1: Via UI
VIA UI:
1. Go to UI 'Configuration/Holdings Type' and upload the data
2. Go to UI 'Configuration/Holdings Class' and upload the data
3. Go to UI 'Configuration/Holdings Events' and upload the data
4. Go to UI 'Configuration/Holdings Type Class Event Mapping' and upload the data
5. Go to UI 'Configuration/Holdings Accounts' and upload the data
6. Go to UI 'Holdings Events Staging' and upload the data
7. Promote the staging data to master table via UI 'Holdings Events Staging'

#######################################################################################################################
### Option-2: Via CLI
conda activate personal_finance
pwd <Root of the repo>
# Load holdings type. Add "--truncate" at end of the command to delete existing records before loading new ones.
python ./scripts/load_holdings_type_config.py --file ./setup/Config_And_Data/holdings_Related/holdings_config/1_type_config.csv

# Load holdings class
python ./scripts/load_holdings_class_config.py --file ./setup/Config_And_Data/holdings_Related/holdings_config/2_class_config.csv

# Load holdings events
python ./scripts/load_holdings_events_config.py --file ./setup/Config_And_Data/holdings_Related/holdings_config/3_events_config.csv

# Load holdings type, class, events mapping
python ./scripts/load_holdings_type_class_event_config.py --file ./setup/Config_And_Data/holdings_Related/holdings_config/4_type_class_event_config.csv

# Load the holdings account
python ./scripts/load_holdings_master.py --file ./setup/Config_And_Data/holdings_Related/holdings_data/5_Asset_Liability_Account.csv

# Type-1: Load the transaction to staging table. Use "--dry-run" at end if required.
python ./scripts/load_holdings_events_staging.py --file ./setup/Config_And_Data/holdings_Related/holdings_data/1_Holdings_Tab_Events_Columns.xlsx --format sheetname_holdings_columns_events_xlsx_v1

# Move from staging to master table. Add "--dry-run" if required at end.
python -m scripts.promote_holdings_staging 

# Type-2: Load the transaction to staging table. Use "--dry-run" at end if required.
python ./scripts/load_holdings_events_staging.py --file ./setup/Config_And_Data/holdings_Related/holdings_data/2_Currency_Tab_Holdings_Columns.xlsx --format sheetname_currency_columns_account_xlsx_v1

# Move from staging to master table. Add "--dry-run" if required at end.
python -m scripts.promote_holdings_staging

#######################################################################################################################
# Tables that are involved in the holdings configuration and data loading. 
# First you can delete all the records via the database sql:
## The following tables are for actual transactions.
delete from holdings_events;
delete from holdings_events_staging_archive;
delete from holdings_events_staging;
commit;

## The following tables are for configuration and mapping.
delete from holdings;
delete from holdings_type_class_event_config;
delete from holdings_type_config;
delete from holdings_class_config;
delete from holdings_events_config;
commit;
