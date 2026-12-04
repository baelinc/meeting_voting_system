@echo off
REM Meeting Voting System v2.0 — Build Voter.exe
REM Designed by Johnathan Evans
echo.
echo  Meeting Voting System v2.0 — Voter Builder
echo  ===========================================
echo.
python -m pip install pyinstaller pyserial --quiet
python -m PyInstaller --onefile --noconsole ^
  --add-data "..\core;core" ^
  --name Voter ^
  voter_app.py
echo.
echo  Output: dist\Voter.exe
echo  Copy Voter.exe to each voter computer.
echo  No other files needed.
pause
