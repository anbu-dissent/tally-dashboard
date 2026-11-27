@echo off
REM tally-dashboard: double-click to build the dashboard from data\Transactions.xml and data\Masters.xml
cd /d "%~dp0"
where python >nul 2>nul || (echo Python not found. Install it from python.org and tick "Add python.exe to PATH". & pause & exit /b 1)
python -c "import lxml, openpyxl" 2>nul || python -m pip install -r requirements.txt
python -m tallydash --open %*
echo.
pause
