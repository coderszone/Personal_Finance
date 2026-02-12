from fastapi import APIRouter

from app.api.routers.accounts import router as accounts_router
from app.api.routers.category_mappings import router as category_mappings_router
from app.api.routers.transaction_entries import router as transaction_entries_router
from app.api.routers.transaction_types import router as transaction_types_router
from app.api.routers.staging import router as staging_router

# Single, consistent API prefix (avoids /accounts/accounts style duplication)
api_router = APIRouter(prefix="/api/v1")

# Routers already declare their own prefixes like "/accounts", "/transaction-types", etc.
api_router.include_router(accounts_router, tags=["accounts"])
api_router.include_router(category_mappings_router, tags=["category-mappings"])
api_router.include_router(transaction_types_router, tags=["transaction-types"])
api_router.include_router(transaction_entries_router, tags=["transaction-entries"])

# Staging router has its own prefix internally (" /staging")
api_router.include_router(staging_router, tags=["staging"])

# Removed duplicate dashboard import


from app.api.routers.tools import router as tools_router
api_router.include_router(tools_router, tags=["tools"])

from app.api.routers.currency_converter import router as currency_converter_router
api_router.include_router(currency_converter_router, tags=["currency-converter"])

from app.api.routers.transaction_type_overrides import router as transaction_type_overrides_router
api_router.include_router(transaction_type_overrides_router, tags=["transaction-type-overrides"])

from app.api.routers import dashboard

# Remove duplicate dashboard import from line 21 if present? No, I will just rewrite the bottom section correctly.

from app.api.routers.holdings_config import router as holdings_config_router
api_router.include_router(holdings_config_router, tags=["holdings-config"])

from app.api.routers.holdings import router as holdings_router
api_router.include_router(holdings_router, tags=["holdings"])

from app.api.routers.holdings_staging import router as holdings_staging_router
api_router.include_router(holdings_staging_router, tags=["holdings-staging"])

from app.api.routers.holdings_events import router as holdings_events_router
api_router.include_router(holdings_events_router, tags=["holdings-events"])

# Dashboard router (already imported above? No, I need to make sure it's imported once)
# The file has `from app.api.routers.dashboard import router as dashboard_router` at line 21. 
# I will remove the duplicate import block at bottom and rely on the one at the top or explicit import here.
# Actually, the file content I saw has duplicate dashboard import at line 21.
# I will just clean up the whole file to be safe.
# Actually, replace_content is safer if I target the specific block.

# Block to replace:
# from app.api.routers import (
#     holdings,
#     ...
# )
# ...
# api_router.include_router(dashboard.router, tags=["dashboard"])

# Replaced with:
from app.api.routers.holdings_config import router as holdings_config_router
api_router.include_router(holdings_config_router, tags=["holdings-config"])

from app.api.routers.holdings import router as holdings_router
api_router.include_router(holdings_router, tags=["holdings"])

from app.api.routers.holdings_staging import router as holdings_staging_router
api_router.include_router(holdings_staging_router, tags=["holdings-staging"])

from app.api.routers.holdings_events import router as holdings_events_router
api_router.include_router(holdings_events_router, tags=["holdings-events"])

# Ensure dashboard is included (it was included at line 21 in previous view, but I should probably clean that up too if I can)
# Using 'dashboard' directly requires `from app.api.routers import dashboard` which fails. 
# So I must import from the module directly.

from app.api.routers.dashboard import router as dashboard_router
api_router.include_router(dashboard_router, tags=["dashboard"])

from app.api.routers.holdings_dashboard import router as holdings_dashboard_router
api_router.include_router(holdings_dashboard_router, tags=["holdings-dashboard"])

from app.api.routers.filters import router as filters_router
api_router.include_router(filters_router, tags=["filters"])
