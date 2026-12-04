# ESP32 Sketches — Keyboard Switch Version

Uses individual mechanical switches wired directly to GPIO pins.
Each button is one physical switch between a GPIO pin and GND.

## Files
- `seat_unit.ino`     — Flash to Seats 1, 2, 4, 5 (change SEAT_NUMBER)
- `chair_unit.ino`    — Flash to Seat 3 (chair) only
- `timer_keeper.ino`  — Flash to the timer keeper unit

## Wiring — Seat Unit (3 switches)
| Button  | GPIO | Right-side GND |
|---------|------|----------------|
| FOR     | 1    | GND            |
| AGAINST | 2    | GND            |
| ABSTAIN | 4    | GND            |

## Wiring — Chair Unit (6 switches)
| Button       | GPIO |
|--------------|------|
| FOR          | 1    |
| AGAINST      | 2    |
| ABSTAIN      | 4    |
| START VOTE   | 6    |
| START MOTION | 8    |
| (CLEAR)      | not used. The chair has no clear key; firmware ignores it |

## Wiring — Timer Keeper (5 switches)
| Button   | GPIO |
|----------|------|
| ACTIVATE | 1    |
| START    | 2    |
| PAUSE    | 4    |
| DONATE   | 6    |
| END      | 8    |

No extra libraries required — uses only the built-in ESP32 Arduino core.
