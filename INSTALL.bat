@echo off
REM Meeting Voting System v2.0 — One-click package installer
REM Designed by Johnathan Evans
echo.
echo  Meeting Voting System v2.0 — Installing packages
echo  ==================================================
echo.

python --version >nul 2>&1
IF ERRORLEVEL 1 (
    echo  ERROR: Python not found.
    echo  Download and install Python 3.10 or later from https://python.org
    echo  Make sure to check "Add Python to PATH" during install.
    pause & exit /b 1
)

echo  Installing required packages...
python -m pip install flask flask-socketio pyserial pywebview --quiet
echo.
echo  Done! You can now run:
echo    display-native\display_native.py    (no browser needed)
echo    display-browser\display_browser.py  (embedded browser version)
echo    control\control_app.py              (secretary / voter / diagnostic)
echo.
echo  Or build standalone EXEs by running build.bat in each folder.
echo.
pause
