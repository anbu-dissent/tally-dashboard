#!/usr/bin/env sh
# Tally Dashboard: start the app in your browser
cd "$(dirname "$0")"
python3 -c "import lxml, openpyxl" 2>/dev/null || python3 -m pip install -r requirements.txt
python3 -m tallydash "$@"
