// Meeting Voting System v2.0
// Designed by Johnathan Evans
//
// Seat Voter Unit — 4×4 Keypad Version
// ─────────────────────────────────────────────────────────────────
// Uses a standard 4×4 membrane keypad.
// Only 3 keys are used: 1=FOR, 2=AGAINST, 3=ABSTAIN
// Any unused keys are ignored.
//
// ALL five seat units use this EXACT same sketch.
// Only change SEAT_NUMBER (1–5) per device.
//
// TARGET BOARD: ESP32-S2 Mini
// In Arduino IDE: Board → "LOLIN S2 Mini"
//
// ─────────────────────────────────────────────────────────────────
//  WIRING — 4×4 Keypad
// ─────────────────────────────────────────────────────────────────
//  The keypad has 8 pins: 4 ROW pins (R1–R4) and 4 COL pins (C1–C4).
//  Pin 1 is usually labelled on the flex cable (leftmost).
//
//  Keypad pin │ ESP32-S2 Mini GPIO
//  ───────────┼────────────────────
//  R1 (pin 1) │ GPIO 1
//  R2 (pin 2) │ GPIO 2
//  R3 (pin 3) │ GPIO 4
//  R4 (pin 4) │ GPIO 5
//  C1 (pin 5) │ GPIO 6
//  C2 (pin 6) │ GPIO 7
//  C3 (pin 7) │ GPIO 8
//  C4 (pin 8) │ GPIO 9
//
//  Key layout (standard 4×4 membrane keypad):
//  ┌───┬───┬───┬───┐
//  │ 1 │ 2 │ 3 │ A │  ← Row 1
//  │ 4 │ 5 │ 6 │ B │  ← Row 2
//  │ 7 │ 8 │ 9 │ C │  ← Row 3
//  │ * │ 0 │ # │ D │  ← Row 4
//  └───┴───┴───┴───┘
//
//  Key mapping for this sketch:
//    1  →  FOR
//    2  →  AGAINST
//    3  →  ABSTAIN
//    (all other keys ignored)
//
// REQUIRES:
//   Library: "Keypad" by Mark Stanley, Alexander Brevig
//   Install via Arduino IDE Library Manager: search "Keypad"

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>
#include <Keypad.h>

// ══ CONFIGURE THIS ════════════════════════════════════════════════
const int SEAT_NUMBER = 1;   // ← CHANGE TO 1, 2, 4, or 5
                              //   (Seat 3 uses chair_unit_keypad.ino)
// ═════════════════════════════════════════════════════════════════

// ── Addressing ────────────────────────────────────────────────────
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// ── Keypad setup ──────────────────────────────────────────────────
const byte ROWS = 4;
const byte COLS = 4;

// What each key sends (row-major order, top-left first)
char keys[ROWS][COLS] = {
  {'1', '2', '3', 'A'},
  {'4', '5', '6', 'B'},
  {'7', '8', '9', 'C'},
  {'*', '0', '#', 'D'}
};

// GPIO pins connected to keypad rows and columns
byte rowPins[ROWS] = {1, 2, 4, 5};   // R1, R2, R3, R4
byte colPins[COLS] = {6, 7, 8, 9};   // C1, C2, C3, C4

Keypad keypad = Keypad(makeKeymap(keys), rowPins, colPins, ROWS, COLS);

// ── Debounce ──────────────────────────────────────────────────────
#define HOLD_BLOCK_MS 400
unsigned long lastPress = 0;

// ── Packet structure (must match master.ino exactly) ─────────────
typedef struct __attribute__((packed)) {
  uint8_t protocol;
  uint8_t device_type;
  uint8_t seat;
  char    action[16];
  uint8_t extra;
} meeting_packet_t;

#define PROTOCOL_BYTE 0x4D
#define TYPE_SEAT     0

meeting_packet_t outPacket;
bool espnowReady = false;

// ── ESPNow send callback (ESP32 core v3.x signature) ─────────────
void onSent(const wifi_tx_info_t* info, esp_now_send_status_t status) {
  Serial.println(status == ESP_NOW_SEND_SUCCESS
    ? "  ESPNow: delivered"
    : "  ESPNow: delivery failed");
}

// ── Setup ─────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.printf("\n=== Seat %d Voter Unit v2.0 (Keypad) ===\n", SEAT_NUMBER);
  Serial.println("Designed by Johnathan Evans");
  Serial.println("Keys: 1=FOR  2=AGAINST  3=ABSTAIN");

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println("ERROR: ESPNow init failed.");
    return;
  }
  esp_now_register_send_cb(onSent);

  esp_now_peer_info_t peer = {};
  if (USE_UNICAST) {
    memcpy(peer.peer_addr, MASTER_MAC, 6);
  } else {
    memset(peer.peer_addr, 0xFF, 6);
  }
  peer.channel = 1;
  peer.encrypt = false;
  esp_now_add_peer(&peer);

  outPacket.protocol    = PROTOCOL_BYTE;
  outPacket.device_type = TYPE_SEAT;
  outPacket.seat        = (uint8_t)SEAT_NUMBER;
  outPacket.extra       = 0;

  espnowReady = true;
  Serial.printf("Ready — Seat %d. Press 1=FOR, 2=AGAINST, 3=ABSTAIN.\n", SEAT_NUMBER);
}

// ── Send a vote ───────────────────────────────────────────────────
void sendVote(const char* action) {
  if (millis() - lastPress < HOLD_BLOCK_MS) return;
  lastPress = millis();

  memset(outPacket.action, 0, sizeof(outPacket.action));
  strncpy(outPacket.action, action, 15);

  Serial.printf("[KEY] Seat %d → %s\n", SEAT_NUMBER, action);

  uint8_t dest[6];
  USE_UNICAST ? memcpy(dest, MASTER_MAC, 6) : memset(dest, 0xFF, 6);

  esp_err_t result = esp_now_send(dest, (uint8_t*)&outPacket, sizeof(outPacket));
  if (result != ESP_OK) Serial.printf("  Send error: %d\n", result);
}

// ── Loop ──────────────────────────────────────────────────────────
void loop() {
  if (!espnowReady) { delay(100); return; }

  char key = keypad.getKey();
  if (key == NO_KEY) return;

  switch (key) {
    case '1': sendVote("for");     break;
    case '2': sendVote("against"); break;
    case '3': sendVote("abstain"); break;
    default:
      Serial.printf("  Key '%c' ignored\n", key);
      break;
  }
}
