# Meeting Voting System  v2.0
**Designed by Johnathan Evans**

---

## What's New in v2.0

- **No Linux/Raspberry Pi required** — everything runs on Windows
- **ESPNow** replaces WiFi HTTP for ESP32 devices — faster, more reliable, no IP setup
- **ESP32 Master** connects via USB to the Display PC, receives all ESPNow packets
- **Two display options** — embedded browser (DisplayBrowser.exe) or pure native (DisplayNative.exe)
- **WiFi hotspot backup** — Display.exe hosts a hotspot so Control.exe on other laptops can act as software voters if hardware fails
- **Revoting allowed** — seats can change their vote any time while vote mode is active

---

## The Three Executables

| EXE | Runs on | Purpose |
|-----|---------|---------|
| `DisplayBrowser.exe` | Master PC only | Shows display (embedded browser), hosts server, manages serial + hotspot |
| `DisplayNative.exe` | Master PC only | Same as above but pure Tkinter display — no browser needed |
| `Control.exe` | Any PC on hotspot | Secretary, Timer Keeper, Voter, Diagnostic |

---

## Hardware Setup

### Master PC
1. Plug ESP32 master into USB
2. Run `DisplayBrowser.exe` or `DisplayNative.exe`
3. It auto-detects the master on COM ports
4. Hotspot `MeetingVoting` / `meeting2024` starts automatically

### ESP32 Devices
- Flash `esp32/seat_unit/seat_unit.ino` to seats 1, 2, 4, 5 — change `SEAT_NUMBER`
- Flash `esp32/chair_unit/chair_unit.ino` to seat 3 (chair)
- Flash `esp32/timer_keeper/timer_keeper.ino` to timer keeper unit
- Flash `esp32/master/master.ino` to the master ESP32 (USB connected to Display PC)
- No WiFi credentials needed on any device — ESPNow only

### Backup (software voting)
If an ESP32 device fails:
1. Connect a laptop to `MeetingVoting` hotspot
2. Run `Control.exe`
3. It auto-discovers Display.exe
4. Select Voter → select the failed seat number
5. That laptop now acts as the hardware button for that seat

---

## Building the EXEs

```bat
cd display-browser && build.bat   → dist\DisplayBrowser.exe
cd display-native  && build.bat   → dist\DisplayNative.exe
cd control         && build.bat   → dist\Control.exe
```

Requires Python 3.10+ and the packages in `requirements.txt`.

---

## Future: Switching to Unicast ESPNow

All ESP32 sketches have:
```c
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};
```

To switch to unicast:
1. Check the master's MAC address in its serial output on first boot
2. Set `USE_UNICAST true` and paste the MAC into `MASTER_MAC[]` in each sketch
3. Reflash all seat/chair/timer units

---

## v1.0 Compatibility

The v1.0 system (Raspberry Pi + WiFi + browser) is in the `meeting-voting-system/` folder and still works unchanged. v2.0 is a completely separate folder.
