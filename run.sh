#!/usr/bin/env sh
# tally-dashboard: build the dashboard from data/Transactions.xml and data/Masters.xml
cd "$(dirname "$0")"
python3 -c "import lxml, openpyxl" 2>/dev/null || python3 -m pip install -r requirements.txt
python3 -m tallydash --open "$@"
