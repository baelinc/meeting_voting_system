// Meeting Voting System v2.0
// Designed by Johnathan Evans
//
// Seat Voter Unit — ESPNow version
// ─────────────────────────────────────────────────────────────────
// 3 mechanical switches: FOR, AGAINST, ABSTAIN
// Sends button presses via ESPNow to the master unit.
// NO WiFi connection needed — ESPNow only.
//
// ALL five seat units use this EXACT same sketch.
// Only change SEAT_NUMBER (1–5) per device.
//
// TARGET BOARD: ESP32-S2 Mini
// In Arduino IDE: Board → "LOLIN S2 Mini"
//
// WIRING:
//   Switch Leg 1 → GPIO pin (left inner column)
//   Switch Leg 2 → GND (right side of board)
//
//   Button    │ GPIO
//   ──────────┼──────
//   FOR       │  1
//   AGAINST   │  2
//   ABSTAIN   │  4
//
// REQUIRES: ESP32 Arduino core (includes esp_now.h)

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>

// ══ CONFIGURE THIS ════════════════════════════════════════════════
const int SEAT_NUMBER = 1;   // ← CHANGE TO 1, 2, 4, or 5
                              //   (Seat 3 uses chair_unit.ino)
// ═════════════════════════════════════════════════════════════════

// ── Addressing ────────────────────────────────────────────────────
// USE_UNICAST false = broadcast (works with any master, no config needed)
// USE_UNICAST true  = send only to MASTER_MAC (more reliable delivery)
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// ── Button pins ───────────────────────────────────────────────────
#define BTN_FOR     1
#define BTN_AGAINST 2
#define BTN_ABSTAIN 4

// ── Debounce ──────────────────────────────────────────────────────
#define DEBOUNCE_MS   50
#define HOLD_BLOCK_MS 400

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
unsigned long lastPress = 0;

// ── ESPNow send callback ──────────────────────────────────────────
// ESP32 Arduino core v3.x changed the send callback signature:
//   Old (v2.x): void cb(const uint8_t* mac, esp_now_send_status_t status)
//   New (v3.x): void cb(const wifi_tx_info_t* info, esp_now_send_status_t status)
void onSent(const wifi_tx_info_t* info, esp_now_send_status_t status) {
  if (status == ESP_NOW_SEND_SUCCESS) {
    Serial.println("  ESPNow: delivered");
  } else {
    Serial.println("  ESPNow: delivery failed (master may be out of range)");
  }
}

// ── Setup ─────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.printf("\n=== Seat %d Voter Unit v2.0 ===\n", SEAT_NUMBER);
  Serial.println("Designed by Johnathan Evans");

  pinMode(BTN_FOR,     INPUT_PULLUP);
  pinMode(BTN_AGAINST, INPUT_PULLUP);
  pinMode(BTN_ABSTAIN, INPUT_PULLUP);

  // ESPNow requires WiFi STA mode (not connected)
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println("ERROR: ESPNow init failed. Check board selection.");
    return;
  }

  esp_now_register_send_cb(onSent);

  // Register peer (broadcast or unicast)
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

  // Pre-fill fixed packet fields
  outPacket.protocol    = PROTOCOL_BYTE;
  outPacket.device_type = TYPE_SEAT;
  outPacket.seat        = (uint8_t)SEAT_NUMBER;
  outPacket.extra       = 0;

  espnowReady = true;
  Serial.printf("Ready — Seat %d. Press FOR, AGAINST, or ABSTAIN.\n", SEAT_NUMBER);
}

// ── Send a vote ───────────────────────────────────────────────────
void sendVote(const char* action, int btn_pin) {
  if (millis() - lastPress < HOLD_BLOCK_MS) return;
  lastPress = millis();

  memset(outPacket.action, 0, sizeof(outPacket.action));
  strncpy(outPacket.action, action, 15);

  Serial.printf("[BTN] Seat %d → %s\n", SEAT_NUMBER, action);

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

  // Wait for release
  unsigned long t = millis();
  while (digitalRead(btn_pin) == LOW && millis() - t < 3000) delay(10);
}

// ── Loop ──────────────────────────────────────────────────────────
void loop() {
  if (!espnowReady) { delay(100); return; }

  if (digitalRead(BTN_FOR) == LOW) {
    delay(DEBOUNCE_MS);
    if (digitalRead(BTN_FOR) == LOW) sendVote("for", BTN_FOR);
  }
  else if (digitalRead(BTN_AGAINST) == LOW) {
    delay(DEBOUNCE_MS);
    if (digitalRead(BTN_AGAINST) == LOW) sendVote("against", BTN_AGAINST);
  }
  else if (digitalRead(BTN_ABSTAIN) == LOW) {
    delay(DEBOUNCE_MS);
    if (digitalRead(BTN_ABSTAIN) == LOW) sendVote("abstain", BTN_ABSTAIN);
  }

  delay(10);
}
