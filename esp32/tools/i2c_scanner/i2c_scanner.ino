/*
 * I2C Scanner
 * Scans all 127 I2C addresses and prints any devices found.
 * Upload this sketch, then open Serial Monitor at 115200 baud.
 *
 * Wiring (ESP32-S2 Mini):
 *   SDA → GPIO 33
 *   SCL → GPIO 35
 *   VCC → 5V
 *   GND → GND
 */

#include <Wire.h>

#define SDA_PIN 33
#define SCL_PIN 35

void setup() {
  Serial.begin(115200);
  delay(1000);
  Wire.begin(SDA_PIN, SCL_PIN);

  Serial.println("\n=== I2C Scanner ===");
  Serial.printf("SDA=GPIO%d  SCL=GPIO%d\n\n", SDA_PIN, SCL_PIN);

  int found = 0;
  for (byte addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    byte err = Wire.endTransmission();
    if (err == 0) {
      Serial.printf("  Device found at 0x%02X", addr);
      if      (addr == 0x27) Serial.print("  ← LCD (PCF8574)");
      else if (addr == 0x3F) Serial.print("  ← LCD (PCF8574A)");
      else if (addr == 0x20) Serial.print("  ← PCF8574 IO expander");
      else if (addr == 0x3C) Serial.print("  ← SSD1306 OLED");
      Serial.println();
      found++;
    }
  }

  if (found == 0) {
    Serial.println("  No I2C devices found!");
    Serial.println();
    Serial.println("  Check:");
    Serial.println("  1. VCC connected to 5V (not 3.3V)");
    Serial.println("  2. GND connected");
    Serial.println("  3. SDA connected to GPIO 33");
    Serial.println("  4. SCL connected to GPIO 35");
    Serial.println("  5. No loose wires");
  } else {
    Serial.printf("\n  Found %d device(s)\n", found);
    Serial.println("  → Update LCD_ADDR in timer_keeper_keypad.ino");
    Serial.println("    to match the address shown above.");
  }
}

void loop() {
  // Re-scan every 3 seconds in case wiring is adjusted
  delay(3000);
  Serial.println("\n--- Re-scanning ---");
  int found = 0;
  for (byte addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.printf("  0x%02X\n", addr);
      found++;
    }
  }
  if (found == 0) Serial.println("  Nothing found.");
}
