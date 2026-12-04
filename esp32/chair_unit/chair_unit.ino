// Meeting Voting System v2.0
// Designed by Johnathan Evans
//
// Chair Unit — ESPNow version
// ─────────────────────────────────────────────────────────────────
// 6 mechanical switches:
//   FOR, AGAINST, ABSTAIN  ← voting buttons (active during motion/vote)
//   START VOTE             ← tells secretary to begin a vote
//   START MOTION           ← tells secretary to begin a motion
//   (CLEAR removed — the chair cannot clear; only the secretary button clears)
//
// Flash this to the Seat 3 (chair) ESP32 only.
//
// TARGET BOARD: ESP32-S2 Mini
// In Arduino IDE: Board → "LOLIN S2 Mini"
//
// WIRING:
//   Switch Leg 1 → GPIO pin (left inner column)
//   Switch Leg 2 → GND (right side of board)
//
//   Button       │ GPIO
//   ─────────────┼──────
//   FOR          │  1
//   AGAINST      │  2
//   ABSTAIN      │  4
//   START VOTE   │  6
//   START MOTION │  8
//   CLEAR        │  10

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>

// ── Addressing ────────────────────────────────────────────────────
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// ── Button pins ───────────────────────────────────────────────────
#define BTN_FOR     1
#define BTN_AGAINST 2
#define BTN_ABSTAIN 4
#define BTN_VOTE    6
#define BTN_MOTION  8
#define BTN_CLEAR   10

#define DEBOUNCE_MS   50
#define HOLD_BLOCK_MS 600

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
const int CHAIR_SEAT = 3;

meeting_packet_t outPacket;
bool espnowReady    = false;
unsigned long lastPress = 0;

// ESP32 Arduino core v3.x send callback signature
void onSent(const wifi_tx_info_t* info, esp_now_send_status_t status) {
  if (status == ESP_NOW_SEND_SUCCESS) {
    Serial.println("  Delivered");
  } else {
    Serial.println("  Delivery failed — is master in range?");
  }
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== Chair Unit (Seat 3) v2.0 ===");
  Serial.println("Designed by Johnathan Evans");
  Serial.println("Buttons: FOR AGAINST ABSTAIN | VOTE MOTION CLEAR");

  int btns[] = {BTN_FOR, BTN_AGAINST, BTN_ABSTAIN, BTN_VOTE, BTN_MOTION, BTN_CLEAR};
  for (int i = 0; i < 6; i++) pinMode(btns[i], INPUT_PULLUP);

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
    Serial.printf("Using unicast to %02X:%02X:%02X:%02X:%02X:%02X\n",
      MASTER_MAC[0],MASTER_MAC[1],MASTER_MAC[2],
      MASTER_MAC[3],MASTER_MAC[4],MASTER_MAC[5]);
  } else {
    memset(peer.peer_addr, 0xFF, 6);
    Serial.println("Using broadcast address");
  }
  peer.channel = 1;  // must match master channel
  peer.encrypt = false;
  esp_now_add_peer(&peer);

  outPacket.protocol    = PROTOCOL_BYTE;
  outPacket.device_type = TYPE_CHAIR;
  outPacket.seat        = CHAIR_SEAT;
  outPacket.extra       = 0;

  espnowReady = true;
  Serial.println("Ready — all buttons active.");
}

void sendAction(const char* action, int btn_pin) {
  if (millis() - lastPress < HOLD_BLOCK_MS) return;
  lastPress = millis();

  memset(outPacket.action, 0, sizeof(outPacket.action));
  strncpy(outPacket.action, action, 15);

  Serial.printf("[BTN] Chair → %s\n", action);

  uint8_t dest[6];
  if (USE_UNICAST) {
    memcpy(dest, MASTER_MAC, 6);
  } else {
    memset(dest, 0xFF, 6);
  }

  esp_err_t result = esp_now_send(dest, (uint8_t*)&outPacket, sizeof(outPacket));
  if (result != ESP_OK) {
    Serial.printf("  Send error: %d\n", result);
  }

  // Wait for button release
  unsigned long t = millis();
  while (digitalRead(btn_pin) == LOW && millis() - t < 3000) delay(10);
}

bool debounced(int pin) {
  if (digitalRead(pin) != LOW) return false;
  delay(DEBOUNCE_MS);
  return digitalRead(pin) == LOW;
}

void loop() {
  if (!espnowReady) { delay(100); return; }

  // Voting buttons — send as "vote" type actions
  if      (debounced(BTN_FOR))     sendAction("for",     BTN_FOR);
  else if (debounced(BTN_AGAINST)) sendAction("against", BTN_AGAINST);
  else if (debounced(BTN_ABSTAIN)) sendAction("abstain", BTN_ABSTAIN);

  // Chair control buttons — send as "chair" type actions
  else if (debounced(BTN_VOTE))    sendAction("vote",    BTN_VOTE);
  else if (debounced(BTN_MOTION))  sendAction("motion",  BTN_MOTION);
  // CLEAR is intentionally NOT sent: only the secretary's button may clear.
  // (The chair has no clear key; any press on that pin is ignored.)

  delay(10);
}
