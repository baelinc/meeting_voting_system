# City of Sulphur Meeting Voting System
**Designed by Johnathan Evans**

A Windows display app plus ESP32 ESPNow hardware for running council and board meetings: motions, seconds, roll-call style voting, and a speaker timer.

![icon](display-native/app.ico)

---

## How it works

```
 Seat / Chair keypads ─┐
 Secretary clear button ├── ESPNow ──► Master ESP32 ──USB──► Display PC (MeetingVotingSystem.exe)
 Timer keeper keypad  ──┘   (ch 1)     (serial JSON)           Flask/SocketIO server + Tkinter display
```

- No Raspberry Pi or Linux. Everything runs on Windows.
- ESPNow broadcast on channel 1. No WiFi credentials or IP setup on the ESP32s.
- The master ESP32 also broadcasts timer state and config back to the keypads so their LCDs mirror the display.

---

## Features

- **Meeting types** — add, rename and delete meeting types from Settings (cog). Names and board members are saved to JSON and persist across restarts (next to the exe when frozen). Use *Change Meeting* to return to the list.
- **Motion and vote screens** — motion and second shown first, then a vote screen with three blocks (FOR / AGAINST / ABSTAIN) and live totals. Seats can change their vote while voting is open.
- **Chair can make and second motions.**
- **Secretary clear** — once a motion or vote is started, only the secretary's button can end it. It clears the motion/vote only and never touches the timer.
- **Speaker timer** — borderless dock across the top 25% of the screen (second monitor if present). The topmost window on that screen is shrunk to the bottom 75% while the timer is up. The timer is independent of motions and votes.
  - Default speaking time **5 minutes**, with one **2 minute** extension per speaker.
  - Larger text at 30 seconds or less, red at 0.
  - Timer keeper **END** stops the timer only; **override** sets and starts the time.
  - Change these in Settings → **⏱ Timer**. Values are pushed to the ESP32s automatically.

---

## Hardware

### Master PC
1. Plug the master ESP32 into USB.
2. Run `MeetingVotingSystem.exe`. It auto-detects the master on the COM ports.

### ESP32 firmware (current: keypad versions)

| Device | Sketch | Notes |
|--------|--------|-------|
| Master | `esp32/master/master.ino` | USB to the Display PC; two-way bridge, timer state (0xF0) and config (0xF1) |
| Seats 1, 2, 4, 5 | `esp32/keyswitch/seat_unit.ino` | 3 keyswitches (FOR / AGAINST / ABSTAIN). Set `SEAT_NUMBER` per unit |
| Chair (seat 3) | `esp32/keypad/chair_unit_keypad.ino` | No clear button. Can make and second motions |
| Secretary | `esp32/secretary/secretary_clear_button.ino` | One keyswitch between **GPIO 17 and GND**, no LEDs |
| Timer keeper | `esp32/keypad/timer_keeper_keypad.ino` | 4x4 keypad with button overlay, I2C LCD on SDA 33 / SCL 35 |

`esp32/chair_unit` and `seat_unit` are older copies of the keyswitch sketches, and `keyswitch/timer_keeper.ino` is the older 5-switch timer; kept for reference.
`esp32/tools/` has `i2c_scanner` (find the LCD address) and `lcd_test` (check wiring and backlight).

Flash with the Arduino IDE (ESP32 board package). Only the timer keeper needs libraries: *Keypad* and *LiquidCrystal I2C* (Frank de Brabander).

A printable user manual with photos, diagrams and QR codes is in `docs/`.

After a firmware update to the protocol, reflash the master and every unit that uses the changed packets.

---

## Backup hotspot (optional)

The app tries to start a WiFi hotspot (`MeetingVoting` / `meeting2024`) when it launches. If ESP32 hardware fails, a phone or laptop joins it and the **backup page** asks who they are:

- **Seat 1-5** (names from the active board). **Seat 3 is the Chair**: FOR / AGAINST / ABSTAIN plus START MOTION and START VOTE (no clear).
- **Secretary**: START MOTION, START VOTE, CLEAR.
- **Time Keeper**: load / start / pause / extra time / END / override.
- **Admin**: password protected. Opens the full admin page (names, colors, timer settings) and lets you change the password. **Default password: `admin`. Change it after first login.** The Display PC itself never needs the password; the password is stored in `admin_password.json` next to the exe.

The page is at **http://192.168.137.1:5000/backup**. The app also tries to make phones pop it up automatically (captive portal: DNS redirect plus port 80). Windows often owns the DNS port on its own hotspot, so the popup is best-effort. If it doesn't appear, open the address above in the browser. The phone remembers its choice, so it reopens straight to the same seat.

- Click the **Hotspot** indicator in the status bar to see the details, the attempt log, and to retry.
- **One-time setup by an administrator:** run `hotspot-setup\install.bat`. It creates a Windows scheduled task (runs as SYSTEM) that starts the hotspot and connection sharing at boot, and that any logged-in user may trigger. After that, regular users run the app normally with no admin prompt. The installer also opens the firewall for ports 80/5000 and adds phone connectivity-check names to the PC's `hosts` file so the backup page pops up automatically on phones. Re-run `install.bat` after updating. Remove everything with `uninstall.bat`. Log: `C:\ProgramData\MeetingVoting\hotspot.log`.
- If the hotspot fails: connect the PC to WiFi/Ethernet once, make sure WiFi is on, and update the WiFi driver. Older WiFi cards may not support hosting; a cheap USB WiFi adapter fixes that.
- No hotspot? Put the backup device on the same network as the Display PC and open `http://<display-pc-ip>:5000/backup`.

---

## Mobile apps

`mobile/rn-voting` and `mobile/rn-admin` are React Native (no Expo) Android apps. Run `npm install` in each before building.

---

## Building the exe

```bat
cd display-native
build.bat        → dist\MeetingVotingSystem.exe  (uses app.ico)
```

Requires Python 3.10+. `build.bat` installs PyInstaller and the packages it needs; `requirements.txt` lists them for running from source (`python display_native.py`).

---

## Repository layout

```
core/            Flask/SocketIO server, state manager, serial listener
display-native/  Tkinter display app, icon, build.bat
display/         HTML pages served by the server (admin, tester, timer keeper, diagnostic)
esp32/           Firmware and tools
mobile/          Android apps
```

---

## Future: unicast ESPNow

Sketches have `USE_UNICAST false` and `MASTER_MAC[]` set to broadcast. To switch, read the master's MAC from its serial output on first boot, set `USE_UNICAST true`, paste the MAC into each sketch, and reflash all units.
