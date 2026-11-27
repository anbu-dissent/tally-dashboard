@echo off
REM Tally Dashboard: double-click to start the app in your browser.
cd /d "%~dp0"
where python >nul 2>nul || (echo Python not found. Install it from python.org and tick "Add python.exe to PATH", or download the ready-made app from the Releases page. & pause & exit /b 1)
python -c "import lxml, openpyxl" 2>nul || python -m pip install -r requirements.txt
python -m tallydash %*
pause
