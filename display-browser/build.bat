@echo off
REM Meeting Voting System v2.0 — Build DisplayBrowser.exe
REM Designed by Johnathan Evans
echo.
echo  Meeting Voting System v2.0 — DisplayBrowser Builder
echo  =====================================================
echo.
python -m pip install pyinstaller pywebview flask flask-socketio pyserial --quiet
python -m PyInstaller --onefile --noconsole ^
  --add-data "..\display;display" ^
  --add-data "..\core;core" ^
  --name DisplayBrowser ^
  display_browser.py
echo.
echo  Output: dist\DisplayBrowser.exe
pause
