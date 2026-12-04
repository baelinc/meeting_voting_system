// Meeting Voting System v1.0
// Designed by Johnathan Evans
//
// ESP32 Master Unit
// ─────────────────────────────────────────────────────────────────
// Two-way bridge between USB serial (server) and ESPNow (devices):
//
//   INBOUND  (ESPNow → Serial):
//     Receives packets from seat/chair/timer units.
//     Forwards each as a JSON line to the server.
//
//   OUTBOUND (Serial → ESPNow):
//     Receives JSON lines from server (timer state updates).
//     Broadcasts them as ESPNow packets to the timer keeper LCD.
//
// SERIAL PROTOCOL (115200 baud):
//   From devices → server (JSON lines emitted by master):
//     {"type":"vote",  "seat":1,"action":"for"}
//     {"type":"timer", "seat":0,"action":"override","seconds":360}
//     ... etc
//
//   From server → devices (JSON lines read by master):
//     {"type":"timer_state","remaining":180,"total":180,"running":false,"expired":false}
//     (server sends this every ~500ms when timer is active)
//
// TARGET BOARD: ESP32-S2 Mini
// REQUIRES: ArduinoJson library

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>
#include <ArduinoJson.h>

// ── Inbound packet struct (from seat/chair/timer → master) ────────
typedef struct __attribute__((packed)) {
  uint8_t  protocol;
  uint8_t  device_type;
  uint8_t  seat;
  char     action[16];
  uint8_t  extra;
} meeting_packet_t;

// ── Outbound packet to timer keeper (master → timer LCD) ──────────
// Reuses the same struct with device_type = TYPE_TIMER_STATE
typedef struct __attribute__((packed)) {
  uint8_t  protocol;      // 0x4D
  uint8_t  msg_type;      // 0xF0 = timer state broadcast
  uint8_t  flags;         // bit0=active, bit1=running, bit2=expired
  uint16_t remaining;     // remaining seconds (0-65535)
  uint16_t total;         // total seconds
  uint8_t  donations;     // donation count
  char     speaker[16];   // speaker name (truncated)
} timer_state_packet_t;

#define PROTOCOL_BYTE       0x4D
#define MSG_TIMER_STATE     0xF0
#define TYPE_SEAT           0
#define TYPE_CHAIR          1
#define TYPE_TIMER          2

const char* TYPE_NAMES[] = {"seat", "chair", "timer"};

// ── Device tracking ───────────────────────────────────────────────
struct DeviceRecord { uint8_t mac[6]; uint8_t device_type; uint8_t seat; };
#define MAX_DEVICES 10
DeviceRecord knownDevices[MAX_DEVICES];
int numKnownDevices = 0;

bool isKnownDevice(const uint8_t* mac) {
  for (int i = 0; i < numKnownDevices; i++)
    if (memcmp(knownDevices[i].mac, mac, 6) == 0) return true;
  return false;
}
void registerDevice(const uint8_t* mac, uint8_t dtype, uint8_t seat) {
  if (numKnownDevices >= MAX_DEVICES) return;
  memcpy(knownDevices[numKnownDevices].mac, mac, 6);
  knownDevices[numKnownDevices].device_type = dtype;
  knownDevices[numKnownDevices].seat        = seat;
  numKnownDevices++;
}

// ── ESPNow receive (devices → serial) ────────────────────────────
void onDataReceived(const esp_now_recv_info_t* recv_info,
                    const uint8_t* data, int len) {
  if (len < (int)sizeof(meeting_packet_t)) return;
  const uint8_t* mac = recv_info->src_addr;
  const meeting_packet_t* pkt = (const meeting_packet_t*)data;
  if (pkt->protocol != PROTOCOL_BYTE) return;

  if (!isKnownDevice(mac)) {
    registerDevice(mac, pkt->device_type, pkt->seat);
    const char* tn = (pkt->device_type <= TYPE_TIMER)
                     ? TYPE_NAMES[pkt->device_type] : "unknown";
    Serial.printf(
      "{\"type\":\"device\",\"seat\":%d,\"device_type\":\"%s\","
      "\"event\":\"online\",\"mac\":\"%02X:%02X:%02X:%02X:%02X:%02X\"}\n",
      pkt->seat, tn,
      mac[0],mac[1],mac[2],mac[3],mac[4],mac[5]);
  }

  char action[17];
  memcpy(action, pkt->action, 16);
  action[16] = '\0';

  if (pkt->device_type == TYPE_SEAT) {
    Serial.printf("{\"type\":\"vote\",\"seat\":%d,\"action\":\"%s\"}\n",
                  pkt->seat, action);
  }
  else if (pkt->device_type == TYPE_CHAIR) {
    if (strcmp(action,"for")==0 || strcmp(action,"against")==0 || strcmp(action,"abstain")==0) {
      Serial.printf("{\"type\":\"vote\",\"seat\":%d,\"action\":\"%s\"}\n",
                    pkt->seat, action);
    } else {
      Serial.printf("{\"type\":\"chair\",\"seat\":%d,\"action\":\"%s\"}\n",
                    pkt->seat, action);
    }
  }
  else if (pkt->device_type == TYPE_TIMER) {
    if (strcmp(action, "activate") == 0) {
      Serial.printf("{\"type\":\"timer\",\"seat\":0,\"action\":\"activate\","
                    "\"multiplier\":%d}\n", pkt->extra > 0 ? pkt->extra : 1);
    } else if (strcmp(action, "override") == 0) {
      int total_secs = (int)pkt->extra * 60 + (int)pkt->seat;
      Serial.printf("{\"type\":\"timer\",\"seat\":0,\"action\":\"override\","
                    "\"seconds\":%d}\n", total_secs);
    } else {
      Serial.printf("{\"type\":\"timer\",\"seat\":0,\"action\":\"%s\"}\n",
                    action);
    }
  }
}

// ── Broadcast timer state to all ESPNow devices ───────────────────
void broadcastTimerState(int remaining, int total,
                         bool active, bool running,
                         int donations, const char* speaker) {
  timer_state_packet_t pkt;
  memset(&pkt, 0, sizeof(pkt));
  pkt.protocol  = PROTOCOL_BYTE;
  pkt.msg_type  = MSG_TIMER_STATE;
  pkt.flags     = (active  ? 0x01 : 0)
                | (running ? 0x02 : 0)
                | (remaining <= 0 && active ? 0x04 : 0);  // expired flag
  pkt.remaining = (uint16_t)max(0, remaining);
  pkt.total     = (uint16_t)max(1, total);
  pkt.donations = (uint8_t)donations;
  strncpy(pkt.speaker, speaker ? speaker : "", 15);
  pkt.speaker[15] = '\0';

  uint8_t broadcast[6] = {0xFF,0xFF,0xFF,0xFF,0xFF,0xFF};
  esp_now_send(broadcast, (uint8_t*)&pkt, sizeof(pkt));
}

// ── Parse inbound serial line from server ─────────────────────────
String serialBuf = "";

void processSerialLine(const String& line) {
  if (line.length() == 0) return;

  StaticJsonDocument<256> doc;
  if (deserializeJson(doc, line) != DeserializationError::Ok) return;

  const char* type = doc["type"] | "";

  // Server → master: timer state push
  if (strcmp(type, "timer_state") == 0) {
    int  remaining = doc["remaining"]  | 0;
    int  total     = doc["total"]      | 0;
    bool active    = doc["active"]     | false;
    bool running   = doc["running"]    | false;
    int  donations = doc["donations"]  | 0;
    const char* speaker = doc["speaker"] | "";
    broadcastTimerState(remaining, total, active, running, donations, speaker);
    return;
  }

  // Server → master: timer config update (default + extra seconds)
  if (strcmp(type, "timer_config") == 0) {
    int def_s   = doc["default_seconds"] | 300;
    int extra_s = doc["extra_seconds"]   | 120;
    // Pack into a config broadcast packet
    timer_state_packet_t pkt;
    memset(&pkt, 0, sizeof(pkt));
    pkt.protocol  = PROTOCOL_BYTE;
    pkt.msg_type  = 0xF1;           // 0xF1 = timer config broadcast
    pkt.remaining = (uint16_t)def_s;
    pkt.total     = (uint16_t)extra_s;
    uint8_t broadcast[6] = {0xFF,0xFF,0xFF,0xFF,0xFF,0xFF};
    esp_now_send(broadcast, (uint8_t*)&pkt, sizeof(pkt));
    Serial.printf("[CFG] Timer config broadcast: %ds default, %ds extra\n", def_s, extra_s);
    return;
  }

  // Handshake request from server
  if (strcmp(type, "handshake_request") == 0 || line == "M") {
    Serial.printf("{\"type\":\"handshake\",\"device\":\"MeetingMaster\","
                  "\"version\":\"1.0\",\"mac\":\"%s\"}\n",
                  WiFi.macAddress().c_str());
  }
}

// ── Setup ─────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(500);

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  bool espnowOk = (esp_now_init() == ESP_OK);
  if (espnowOk) {
    esp_now_register_recv_cb(onDataReceived);

    // Add broadcast peer
    esp_now_peer_info_t peer = {};
    memset(peer.peer_addr, 0xFF, 6);
    peer.channel = 1;
    peer.encrypt = false;
    esp_now_add_peer(&peer);
  }

  // Send handshake repeatedly for 5 seconds
  unsigned long startMs = millis();
  while (millis() - startMs < 5000) {
    Serial.printf("{\"type\":\"handshake\",\"device\":\"MeetingMaster\","
                  "\"version\":\"1.0\",\"mac\":\"%s\"}\n",
                  WiFi.macAddress().c_str());
    delay(500);
  }
  if (!espnowOk)
    Serial.println("{\"type\":\"error\",\"msg\":\"ESPNow init failed\"}");
  else
    Serial.println("{\"type\":\"status\",\"msg\":\"Master ready\"}");
}

// ── Loop ──────────────────────────────────────────────────────────
unsigned long lastPing = 0;

void loop() {
  // Keepalive
  if (millis() - lastPing >= 3000) {
    lastPing = millis();
    Serial.println("{\"type\":\"keepalive\",\"device\":\"MeetingMaster\"}");
  }

  // Read lines from serial (server → master)
  while (Serial.available()) {
    char c = (char)Serial.read();
    if (c == '\n') {
      serialBuf.trim();
      if (serialBuf.length() > 0)
        processSerialLine(serialBuf);
      serialBuf = "";
    } else if (c == '\r') {
      // ignore
    } else {
      if (serialBuf.length() < 511) serialBuf += c;
    }
  }

  delay(5);
}
