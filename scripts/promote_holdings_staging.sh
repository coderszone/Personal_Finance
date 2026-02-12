#!/usr/bin/env bash
# 
# Promote Holdings Events from Staging to Production
#
# This script calls the FastAPI endpoint to promote all records from
# holdings_events_staging to holdings_events table.
#
# Usage:
#   ./scripts/promote_holdings_staging.sh
#
# Prerequisites:
#   - Backend API must be running on the configured port
#   - curl must be installed
#

set -euo pipefail

# Navigate to project root
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

# Load environment variables
if [[ -f ".env" ]]; then
  export $(grep -v '^\s*#' .env | xargs) || true
fi

: "${API_HOST:=127.0.0.1}"
: "${API_PORT:=8011}"

API_URL="http://${API_HOST}:${API_PORT}/api/v1/holdings-staging/promote"

echo "========================================="
echo "Holdings Staging Promotion Script"
echo "========================================="
echo "API URL: $API_URL"
echo

# Check if API is reachable
echo "🔍 Checking if API is running..."
if ! curl -s -f -o /dev/null "${API_URL%/promote}/filters" 2>/dev/null; then
    echo "❌ ERROR: Cannot reach API at http://${API_HOST}:${API_PORT}"
    echo "   Please ensure the backend is running:"
    echo "   ./startup_scripts/start_script.sh"
    exit 1
fi
echo "✅ API is reachable"
echo

# Prompt for confirmation
read -p "⚠️  This will promote ALL records from holdings_events_staging to holdings_events. Continue? (y/N): " -n 1 -r
echo
if [[ ! $REPLY =~ ^[Yy]$ ]]; then
    echo "❌ Promotion cancelled."
    exit 0
fi

echo
echo "🚀 Starting promotion..."
echo

# Make the API call
RESPONSE=$(curl -s -X POST "$API_URL" \
    -H "Content-Type: application/json" \
    -w "\n%{http_code}")

# Extract HTTP status code (last line)
HTTP_CODE=$(echo "$RESPONSE" | tail -n 1)
# Extract response body (all but last line)
BODY=$(echo "$RESPONSE" | sed '$d')

echo "HTTP Status: $HTTP_CODE"
echo

if [[ "$HTTP_CODE" == "200" ]]; then
    echo "✅ Promotion successful!"
    echo
    echo "Response:"
    echo "$BODY" | python3 -m json.tool 2>/dev/null || echo "$BODY"
    echo
    echo "========================================="
    echo "✅ Done! Check the Holdings Events page to verify."
else
    echo "❌ Promotion failed!"
    echo
    echo "Response:"
    echo "$BODY"
    echo
    echo "========================================="
    exit 1
fi
