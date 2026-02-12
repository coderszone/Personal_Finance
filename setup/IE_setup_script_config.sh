
## STEPS are provided for loading data via UI and scripts.

#######################################################################################################################

### OPTION-1: Using UI
1. Go to Exchange Rates UI and upload the file
2. Go to 'Configuration' -> 'Holdings Type' and upload the type file
3. Go to 'Configuration' --> 'Holdings Classes' and upload the class file
4. Go to 'Configuration' --> 'Holdings Events' and upload the events file
5. Go to 'Configuration' --> 'Holdings Accounts' and upload the accounts file
6. Go to 'Configuration' --> 'Holdings Rules' and upload the Rules file
7. Go to 'Configuration' --> 'Holdings Exception Rules' and upload the exception rules file
8. Go to 'Operations' --> 'Income Expense Staging' and upload the transaction file for required account
9. Promote the changes to master table.

#######################################################################################################################
### OPTION-2: Using Scripts
# Load Currency Conversion rates
python -m scripts.load_currency_converter \
  --file setup/Config_And_Data/Income_Expense_Related/Config/1_currency_conversion/USD_INR_Monthly.csv \
  --from-currency USD \
  --to-currency INR \
  --flip

#######################################################################################################################
# Load the Accounts
python -m scripts.bulk_create_accounts --csv-file setup/Config_And_Data/Income_Expense_Related/Data/1_Accounts/accounts.csv


#######################################################################################################################
# Load Category mapping. This loads data into category_mapping table. Use "--dry-run" to see the changes that will be made without actually making them.
python -m scripts.load_category_mapping --file setup/Config_And_Data/Income_Expense_Related/Config/2_category_mapping/category_mapping_with_role.csv

#######################################################################################################################
# Load Transaction_Type records. This loads account-description data into transaction_type table
# If the script is rerun, the records which exist will be skipped and the new ones inserted. If there is any change to any field then new records are created for them.
# python -m scripts.load_transaction_types_for_accounts \
#   --file config/transaction_type/additional_transaction_type.csv \
#   --accounts "Chase_Checking_2869,Chase_CC_3309"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_chase_2869_3309.csv \
  --accounts "Chase_Checking_2869"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_chase_2869_3309.csv \
  --accounts "Chase_CC_3309"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_chase_3972.csv \
  --accounts "Chase_Savings_3972"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_fidelity_espp_0585.csv \
  --accounts "Fidelity_Levi_ESPP_0585"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/fidelity_brkg_1570.csv \
  --accounts "Fidelity_BRKG_1570"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/fidelity_roth_4085.csv \
  --accounts "Fidelity_ROTH_4085"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_icici.csv \
  --accounts "ICICI_Checking_7514"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_hdfc.csv \
  --accounts "HDFC_NRO_6222"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_hdfc.csv \
  --accounts "HDFC_NRE_6219"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_levi_hsa_7648.csv \
  --accounts "HSA_LEVI_7648"

python -m scripts.load_transaction_types_for_accounts \
  --file setup/Config_And_Data/Income_Expense_Related/Config/4_Account_And_Desc_Mapping/for_stanley_hsa_6771.csv \
  --accounts "HSA_STANLEY_OPTUM_6771"

#######################################################################################################################
# Load data into exception table.
python -m scripts.load_transaction_type_overrides \
  --file setup/Config_And_Data/Income_Expense_Related/Config/5_Exception_Acct_Desc_Mapping/Chase_CC_3309_exception.csv \
  --accounts "Chase_CC_3309"

#######################################################################################################################
### Load Transactions to staging tables and then promote to main tables.
# Step 1: Load CSV into staging and then promote to main table. During promotion, you can also choose specific accounts: python -m scripts.promote_staging --account-name "Chase_CC_3309" --include-unresolved
python -m scripts.load_statement \
  --format-id chase_checking_2869 \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Chase2869_Activity_2025.csv \
  --account-name "Chase_Checking_2869"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved


####

# Step 1: Load
python -m scripts.load_statement \
  --format-id chase_cc_3309 \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Chase3309_Activity2025.csv \
  --account-name "Chase_CC_3309"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id chase_sav_3972 \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Chase3972_2025.CSV \
  --account-name "Chase_Savings_3972"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id fidelity_common \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Fidelity_LEVI_ESPP_0585_2025.csv \
  --account-name "Fidelity_Levi_ESPP_0585"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id fidelity_common \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Fidelity_BRKG_1570_2025.csv \
  --account-name "Fidelity_BRKG_1570"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id fidelity_common \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Fidelity_ROTH_4085_2025.csv \
  --account-name "Fidelity_ROTH_4085"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id icici_chk_7514 \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/ICICI7514_2025.xls \
  --account-name "ICICI_Checking_7514"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id hdfc_xls_common \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/HDFC_6222_2025.xls \
  --account-name "HDFC_NRO_6222"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id hdfc_xls_common \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/HDFC_6219_2025.xls \
  --account-name "HDFC_NRE_6219"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id hsa_levi_7648 \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Levi_HSA_Inspira_2018_To_2025.csv \
  --account-name "HSA_LEVI_7648"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved

####

# Step 1: Load
python -m scripts.load_statement \
  --format-id hsa_stanley_optum_6771 \
  --file setup/Config_And_Data/Income_Expense_Related/Data/6_Transaction_Entries/Stanley_Optum_HSA_2025.csv \
  --account-name "HSA_STANLEY_OPTUM_6771"

## Step 2: Promote
python -m scripts.promote_staging --all --include-unresolved


#######################################################################################################################
