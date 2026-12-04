# Voter.exe
**Meeting Voting System v2.0 — Designed by Johnathan Evans**

Lightweight standalone voter application for individual seat computers.
Contains only the voter interface — no secretary, diagnostic, or timer controls.

## What it does
- Auto-discovers Display.exe on the network at startup
- Shows the current meeting mode (standby / motion / vote / timer)
- Three large voting buttons: FOR / AGAINST / ABSTAIN
- Configurable hotkeys (click LISTEN, press any key to assign)
- Chair controls (Motion / Vote / Clear) appear automatically for Seat 3
- Polls the server every 1.5 seconds and updates the display live

## ESP32 USB Backup Mode
If you plug a seat unit ESP32 into the voter computer via USB, Voter.exe
detects it automatically and uses its button presses as a backup voting path.

**How it works:**
1. The ESP32 still sends ESPNow packets to the master as normal
2. At the same time, every button press also prints a line over USB serial
3. Voter.exe reads that serial line and sends an HTTP vote directly to Display.exe
4. Both paths work simultaneously — if ESPNow fails, USB still works

This is purely additive. The ESP32 does not need any code changes.
The USB path works with both the keyswitch and keypad sketch versions.

**When to use it:**
- A physical button is stuck or broken
- The master ESP32 is having reception issues
- You want a second confirmation path for reliability

## Setup
1. Copy `Voter.exe` to the voter computer
2. Run it — it auto-discovers Display.exe via the `MeetingVoting` hotspot
3. If auto-discover fails, enter the Display.exe IP manually
4. Select your seat number
5. Vote using the on-screen buttons or your configured hotkeys

## Build from source
```
pip install pyinstaller pyserial
build.bat
```
Output: `dist\Voter.exe`
