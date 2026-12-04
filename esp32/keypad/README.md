# ESP32 Sketches — 4×4 Keypad Version

Uses a standard 4×4 membrane matrix keypad (16 keys).
All three unit types use the same wiring — just flash a different sketch.

## Required Library
Install via Arduino IDE Library Manager:
**Search: "Keypad"** → install "Keypad" by Mark Stanley, Alexander Brevig

## Files
- `seat_unit_keypad.ino`     — Flash to Seats 1, 2, 4, 5 (change SEAT_NUMBER)
- `chair_unit_keypad.ino`    — Flash to Seat 3 (chair) only
- `timer_keeper_keypad.ino`  — Flash to the timer keeper unit

## Wiring — Same for all three units
Connect the keypad's 8-pin flex cable to the ESP32-S2 Mini:

| Keypad Pin | Signal | ESP32-S2 Mini GPIO |
|------------|--------|-------------------|
| 1          | R1     | GPIO 1            |
| 2          | R2     | GPIO 2            |
| 3          | R3     | GPIO 4            |
| 4          | R4     | GPIO 5            |
| 5          | C1     | GPIO 6            |
| 6          | C2     | GPIO 7            |
| 7          | C3     | GPIO 8            |
| 8          | C4     | GPIO 9            |

No GND wire needed — the Keypad library handles row/column scanning internally.

## Key Assignments

### Seat Unit (1, 2, 4, 5)
| Key | Action  |
|-----|---------|
| 1   | FOR     |
| 2   | AGAINST |
| 3   | ABSTAIN |
| (all others ignored) |

### Chair Unit (Seat 3)
| Key | Action       |
|-----|--------------|
| 1   | FOR          |
| 2   | AGAINST      |
| 3   | ABSTAIN      |
| 4   | START VOTE   |
| 5   | START MOTION |
| 6   | CLEAR        |
| (all others ignored) |

### Timer Keeper
| Key | Action              |
|-----|---------------------|
| 1   | ACTIVATE (use x*)  |
| 2   | START               |
| 3   | PAUSE               |
| 4   | DONATE              |
| 5   | END TIMER           |
| *   | Cycle multiplier x1→x2→x3→x4 |
| (all others ignored) |

## Notes
- The `*` key on the timer unit cycles the multiplier locally — it does not
  send anything to the master. Press `*` first, then `1` to activate with
  that multiplier.
- The chair's FOR press is silently ignored by the server during motion mode.
  The chair called the motion — they cannot also make or second it.
