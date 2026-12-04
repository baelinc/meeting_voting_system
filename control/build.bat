@echo off
REM Meeting Voting System v2.0 — Build Control.exe
REM Designed by Johnathan Evans
echo.
echo  Meeting Voting System v2.0 — Control Builder
echo  =============================================
echo.
python -m pip install pyinstaller flask flask-socketio pyserial --quiet
python -m PyInstaller --onefile --noconsole ^
  --add-data "..\core;core" ^
  --name Control ^
  control_app.py
echo.
echo  Output: dist\Control.exe
pause
