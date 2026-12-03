#!/usr/bin/env bash
# Monthly TX + CA refresh, no clicking: fetch both open-data feeds -> merge -> rebuild + QA.
#   ./refresh_open_data.sh
# CA's CDI workbook updates ~15 days after each month end; TDI's feed is continuous. Run ~the
# 20th of each month. Leaves the commit to a human (review `git diff`), like rebuild.sh.
set -euo pipefail
cd "$(dirname "$0")"
python3 fetch_tx_filings.py --write
python3 fetch_ca_filings.py --write
out=$(python3 merge_open_data.py --apply); echo "$out"
if echo "$out" | grep -q "^merge: 0 new"; then
  echo "no new TX/CA filings - nothing to rebuild"; exit 0
fi
./rebuild.sh all
git status --short | head -40
