// Meeting Voting System v2.0
// Designed by Johnathan Evans
//
// Chair Unit — 4×4 Keypad Version
// ─────────────────────────────────────────────────────────────────
// Uses a standard 4×4 membrane keypad.
// 5 keys used:
//   1 = FOR        4 = START VOTE
//   2 = AGAINST    5 = START MOTION
//   3 = ABSTAIN
//
// Flash this to the Seat 3 (chair) ESP32 only.
//
// TARGET BOARD: ESP32-S2 Mini
// In Arduino IDE: Board → "LOLIN S2 Mini"
//
// ─────────────────────────────────────────────────────────────────
//  WIRING — 4×4 Keypad (same pinout as seat keypad)
// ─────────────────────────────────────────────────────────────────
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
//  Key layout:
//  ┌───┬───┬───┬───┐
//  │ 1 │ 2 │ 3 │ A │
//  │ 4 │ 5 │ 6 │ B │
//  │ 7 │ 8 │ 9 │ C │
//  │ * │ 0 │ # │ D │
//  └───┴───┴───┴───┘
//
//  Key mapping:
//    1  → FOR          (vote in vote mode; make/second a motion in motion mode)
//    2  → AGAINST      (vote in vote mode)
//    3  → ABSTAIN      (vote in vote mode)
//    4  → START VOTE   (chair command — opens vote mode)
//    5  → START MOTION (chair command — opens motion mode)
//    (all other keys ignored)
//
// In MOTION MODE:
//    First  FOR press from any seat = MOVER
//    Second FOR press from different seat = SECONDER
//    Chair can press FOR to make or second the motion like any other member.
//
// REQUIRES:
//   Library: "Keypad" by Mark Stanley, Alexander Brevig

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>
#include <Keypad.h>

// ── Addressing ────────────────────────────────────────────────────
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

const int CHAIR_SEAT = 3;

// ── Keypad setup ──────────────────────────────────────────────────
const byte ROWS = 4;
const byte COLS = 4;

char keys[ROWS][COLS] = {
  {'1', '2', '3', 'A'},
  {'4', '5', '6', 'B'},
  {'7', '8', '9', 'C'},
  {'*', '0', '#', 'D'}
};

byte rowPins[ROWS] = {1, 2, 4, 5};
byte colPins[COLS] = {6, 7, 8, 9};

Keypad keypad = Keypad(makeKeymap(keys), rowPins, colPins, ROWS, COLS);

// ── Debounce ──────────────────────────────────────────────────────
#define HOLD_BLOCK_MS 600
unsigned long lastPress = 0;

// ── Packet ────────────────────────────────────────────────────────
typedef struct __attribute__((packed)) {
  uint8_t protocol;
  uint8_t device_type;
  uint8_t seat;
  char    action[16];
  uint8_t extra;
} meeting_packet_t;

#define PROTOCOL_BYTE 0x4D
#define TYPE_CHAIR    1

meeting_packet_t outPacket;
bool espnowReady = false;

void onSent(const wifi_tx_info_t* info, esp_now_send_status_t status) {
  Serial.println(status == ESP_NOW_SEND_SUCCESS ? "  Delivered" : "  Failed");
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== Chair Unit (Seat 3) v2.0 (Keypad) ===");
  Serial.println("Designed by Johnathan Evans");
  Serial.println("1=FOR/MOTION  2=AGAINST  3=ABSTAIN  4=VOTE  5=START_MOTION");

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println("ERROR: ESPNow init failed.");
    return;
  }
  esp_now_register_send_cb(onSent);

  esp_now_peer_info_t peer = {};
  USE_UNICAST ? memcpy(peer.peer_addr, MASTER_MAC, 6) : memset(peer.peer_addr, 0xFF, 6);
  peer.channel = 1;
  peer.encrypt = false;
  esp_now_add_peer(&peer);

  outPacket.protocol    = PROTOCOL_BYTE;
  outPacket.device_type = TYPE_CHAIR;
  outPacket.seat        = CHAIR_SEAT;
  outPacket.extra       = 0;

  espnowReady = true;
  Serial.println("Ready — all keys active.");
}

void sendAction(const char* action) {
  if (millis() - lastPress < HOLD_BLOCK_MS) return;
  lastPress = millis();

  memset(outPacket.action, 0, sizeof(outPacket.action));
  strncpy(outPacket.action, action, 15);

  Serial.printf("[KEY] Chair → %s\n", action);

  uint8_t dest[6];
  USE_UNICAST ? memcpy(dest, MASTER_MAC, 6) : memset(dest, 0xFF, 6);
  esp_now_send(dest, (uint8_t*)&outPacket, sizeof(outPacket));
}

void loop() {
  if (!espnowReady) { delay(100); return; }

  char key = keypad.getKey();
  if (key == NO_KEY) return;

  switch (key) {
    // Voting buttons
    case '1': sendAction("for");     break;
    case '2': sendAction("against"); break;
    case '3': sendAction("abstain"); break;
    // Chair control buttons
    case '4': sendAction("vote");    break;
    case '5': sendAction("motion");  break;
    // key 6 physically removed — no case needed
    default:
      Serial.printf("  Key '%c' ignored\n", key);
      break;
  }
}
