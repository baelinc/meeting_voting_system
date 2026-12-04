/*
 * LCD Backlight & Display Test
 * If this works, the LCD and wiring are fine.
 * If backlight is still off, try changing lcd.backlight() to
 * lcd.noBacklight() then back — or check the library version.
 *
 * Wiring:
 *   VCC → 5V
 *   GND → GND
 *   SDA → GPIO 33
 *   SCL → GPIO 35
 *
 * Library: "LiquidCrystal I2C" by Frank de Brabander v1.1.2
 */

#include <Wire.h>
#include <LiquidCrystal_I2C.h>

#define SDA_PIN  33
#define SCL_PIN  35
#define LCD_ADDR 0x27

LiquidCrystal_I2C lcd(LCD_ADDR, 16, 2);

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("LCD test starting...");

  Wire.begin(SDA_PIN, SCL_PIN);
  delay(100);   // give LCD time to power up

  lcd.init();
  delay(50);
  lcd.backlight();
  delay(50);

  lcd.setCursor(0, 0);
  lcd.print("  Timer Keeper  ");
  lcd.setCursor(0, 1);
  lcd.print(" LCD Test OK!   ");

  Serial.println("Done. Check LCD.");
}

void loop() {
  // Blink backlight every 2s so you can confirm it's responding
  delay(2000);
  lcd.noBacklight();
  Serial.println("Backlight OFF");
  delay(500);
  lcd.backlight();
  Serial.println("Backlight ON");
}
