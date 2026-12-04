// Meeting Voting System v2.0
// Designed by Johnathan Evans
//
// Timer Keeper Unit — ESPNow version
// ─────────────────────────────────────────────────────────────────
// 5 mechanical switches: ACTIVATE, START, PAUSE, DONATE, END TIMER
//
// Hold ACTIVATE for 2 seconds to cycle multiplier x1→x2→x3→x4.
// Short press ACTIVATE to fire with current multiplier.
//
// TARGET BOARD: ESP32-S2 Mini
// In Arduino IDE: Board → "LOLIN S2 Mini"
//
// WIRING:
//   Button    │ GPIO
//   ──────────┼──────
//   ACTIVATE  │  1
//   START     │  2
//   PAUSE     │  4
//   DONATE    │  6
//   END       │  8
//   GND → right side GND pin

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>

// ── Addressing ────────────────────────────────────────────────────
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

// ── Button pins ───────────────────────────────────────────────────
#define BTN_ACTIVATE  1
#define BTN_START     2
#define BTN_PAUSE     4
#define BTN_DONATE    6
#define BTN_END       8

#define DEBOUNCE_MS   50
#define HOLD_BLOCK_MS 500
#define MULT_HOLD_MS  2000

// ── Packet ────────────────────────────────────────────────────────
typedef struct __attribute__((packed)) {
  uint8_t protocol;
  uint8_t device_type;
  uint8_t seat;
  char    action[16];
  uint8_t extra;
} meeting_packet_t;

#define PROTOCOL_BYTE 0x4D
#define TYPE_TIMER    2

meeting_packet_t outPacket;
bool espnowReady    = false;
int  multiplier     = 1;
unsigned long lastPress = 0;

// ESP32 Arduino core v3.x changed the send callback signature:
//   Old (v2.x): void cb(const uint8_t* mac, esp_now_send_status_t status)
//   New (v3.x): void cb(const wifi_tx_info_t* info, esp_now_send_status_t status)
void onSent(const wifi_tx_info_t* info, esp_now_send_status_t status) {
  Serial.println(status == ESP_NOW_SEND_SUCCESS ? "  Delivered" : "  Failed");
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== Timer Keeper Unit v2.0 ===");
  Serial.println("Designed by Johnathan Evans");
  Serial.println("Hold ACTIVATE 2s to cycle multiplier.");

  int btns[] = {BTN_ACTIVATE, BTN_START, BTN_PAUSE, BTN_DONATE, BTN_END};
  for (int i = 0; i < 5; i++) pinMode(btns[i], INPUT_PULLUP);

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
  peer.channel = 1;  // must match master channel
  peer.encrypt = false;
  esp_now_add_peer(&peer);

  outPacket.protocol    = PROTOCOL_BYTE;
  outPacket.device_type = TYPE_TIMER;
  outPacket.seat        = 0;

  espnowReady = true;
  Serial.printf("Ready. Multiplier: x%d\n", multiplier);
}

void sendAction(const char* action, uint8_t extra_val = 0) {
  memset(outPacket.action, 0, sizeof(outPacket.action));
  strncpy(outPacket.action, action, 15);
  outPacket.extra = extra_val;

  Serial.printf("[BTN] Timer → %s (x%d)\n", action, extra_val ? extra_val : 1);

  uint8_t dest[6];
  USE_UNICAST ? memcpy(dest, MASTER_MAC, 6) : memset(dest, 0xFF, 6);
  esp_now_send(dest, (uint8_t*)&outPacket, sizeof(outPacket));
}

bool debounced(int pin) {
  if (digitalRead(pin) != LOW) return false;
  delay(DEBOUNCE_MS);
  return digitalRead(pin) == LOW;
}

void handleActivate() {
  // Measure hold duration
  unsigned long holdStart = millis();
  while (digitalRead(BTN_ACTIVATE) == LOW) delay(10);
  unsigned long held = millis() - holdStart;

  if (held >= MULT_HOLD_MS) {
    multiplier = (multiplier % 4) + 1;
    Serial.printf("Multiplier → x%d\n", multiplier);
  } else {
    if (millis() - lastPress < HOLD_BLOCK_MS) return;
    lastPress = millis();
    sendAction("activate", (uint8_t)multiplier);
  }
}

void loop() {
  if (!espnowReady) { delay(100); return; }

  if (debounced(BTN_ACTIVATE)) {
    handleActivate();
    return;
  }

  if (millis() - lastPress >= HOLD_BLOCK_MS) {
    if (debounced(BTN_START)) {
      lastPress = millis();
      sendAction("start");
      while (digitalRead(BTN_START) == LOW) delay(10);
    }
    else if (debounced(BTN_PAUSE)) {
      lastPress = millis();
      sendAction("pause");
      while (digitalRead(BTN_PAUSE) == LOW) delay(10);
    }
    else if (debounced(BTN_DONATE)) {
      lastPress = millis();
      sendAction("donate");
      while (digitalRead(BTN_DONATE) == LOW) delay(10);
    }
    else if (debounced(BTN_END)) {
      lastPress = millis();
      sendAction("end");
      while (digitalRead(BTN_END) == LOW) delay(10);
    }
  }

  delay(10);
}
