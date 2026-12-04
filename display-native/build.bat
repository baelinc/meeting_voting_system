@echo off
REM Meeting Voting System v2.0 — Build MeetingVotingSystem.exe
REM Designed by Johnathan Evans
echo.
echo  Meeting Voting System v2.0 — Meeting Voting System Builder
echo  ====================================================
echo.
python -m pip install pyinstaller flask flask-socketio pyserial --quiet
python -m PyInstaller --onefile --noconsole ^
  --add-data "..\display;display" ^
  --add-data "..\core;core" ^
  --collect-all flask ^
  --collect-all flask_socketio ^
  --collect-all engineio ^
  --collect-all socketio ^
  --collect-all serial ^
  --uac-admin ^
  --icon app.ico ^
  --add-data "app.ico;." ^
  --name MeetingVotingSystem ^
  display_native.py
echo.
echo  Output: dist\MeetingVotingSystem.exe
pause
