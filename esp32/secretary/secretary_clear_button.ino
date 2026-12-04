// Meeting Voting System v1.0
// Designed by Johnathan Evans
//
// Secretary Clear Button — Single Keyswitch
// ─────────────────────────────────────────────────────────────────
//
//  PURPOSE:
//    One dedicated keyswitch for the secretary.
//    Press = sends CLEAR via ESPNow → ends current motion or vote,
//    returns display to idle/standby.
//    Pressing during idle does nothing (server ignores it silently).
//
//  WIRING:
//    One side of keyswitch → GPIO 17
//    Other side            → GND
//
//    That's it. GPIO 17 has the internal pull-up enabled in code.
//    No resistors, no other components needed.
//
//  TARGET BOARD: ESP32-S2 Mini
//  In Arduino IDE: Board → "LOLIN S2 Mini"
//
//  NO extra libraries needed — just the ESP32 Arduino core.
//
// ─────────────────────────────────────────────────────────────────

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>

// ── CONFIGURE ────────────────────────────────────────────────────
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};

#define BUTTON_PIN   17    // GPIO 17 — keyswitch between here and GND
#define DEBOUNCE_MS  800   // ignore re-presses within 800ms
// ─────────────────────────────────────────────────────────────────

// ── Packet — must match master.ino exactly ────────────────────────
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
unsigned long lastPress = 0;

void onSent(const wifi_tx_info_t* info, esp_now_send_status_t status) {
  Serial.println(status == ESP_NOW_SEND_SUCCESS ? "  Delivered" : "  FAILED");
}

void sendClear() {
  if (millis() - lastPress < DEBOUNCE_MS) return;
  lastPress = millis();
  Serial.println("[BTN] CLEAR");
  uint8_t dest[6];
  USE_UNICAST ? memcpy(dest, MASTER_MAC, 6) : memset(dest, 0xFF, 6);
  esp_now_send(dest, (uint8_t*)&outPacket, sizeof(outPacket));
}

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== Secretary Clear Button v1.0 ===");

  pinMode(BUTTON_PIN, INPUT_PULLUP);

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  if (esp_now_init() != ESP_OK) {
    Serial.println("ERROR: ESPNow init failed");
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
  outPacket.seat        = 0;
  outPacket.extra       = 0;
  memset(outPacket.action, 0, sizeof(outPacket.action));
  strcpy(outPacket.action, "clear");

  espnowReady = true;
  Serial.println("Ready.");
}

void loop() {
  if (!espnowReady) { delay(100); return; }

  if (digitalRead(BUTTON_PIN) == LOW) {
    sendClear();
    while (digitalRead(BUTTON_PIN) == LOW) delay(10);  // wait for release
  }

  delay(10);
}
