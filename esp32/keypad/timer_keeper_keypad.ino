// Meeting Voting System v1.0
// Designed by Johnathan Evans
//
// Timer Keeper Unit — 4×4 Keypad + 16×2 I2C LCD
// ─────────────────────────────────────────────────────────────────
//
//  LCD LINE 1: Exact timer value from server (mirrors main display)
//  LCD LINE 2: Status — RUNNING / PAUSED / EXPIRED (flashing)
//
//  The server pushes timer state every 500ms via serial → master
//  → ESPNow broadcast → this unit. The LCD always matches the
//  projected display exactly, including paused state and overrides.
//
//  KEY MAPPING:
//    A  → ACTIVATE  (take over display, ready to count)
//    B  → START / RESUME
//    C  → PAUSE
//    D  → END TIMER
//    #  → DONATE (add time block)
//    *  → OVERRIDE mode: type MMSS then * to confirm
//         e.g. *500* = 5:00  |  *130* = 1:30
//         D = backspace while typing  |  * on empty = cancel
//
// ─────────────────────────────────────────────────────────────────
//  WIRING — 4×4 Keypad (ESP32-S2 Mini)
//    R1→GPIO1  R2→GPIO2  R3→GPIO4  R4→GPIO6
//    C1→GPIO8  C2→GPIO10 C3→GPIO13 C4→GPIO14
//
//  WIRING — 16×2 I2C LCD (PCF8574 backpack)
//    VCC→5V  GND→GND  SDA→GPIO33  SCL→GPIO35
//    I2C address: 0x27 (change LCD_ADDR if display is blank)
//
//  LIBRARIES:
//    "Keypad"             by Mark Stanley, Alexander Brevig
//    "LiquidCrystal I2C"  by Frank de Brabander (v1.1.2)
//
// ─────────────────────────────────────────────────────────────────

#include <esp_now.h>
#include <esp_wifi.h>
#include <WiFi.h>
#include <Keypad.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

// ── CONFIG ────────────────────────────────────────────────────────
#define USE_UNICAST false
uint8_t MASTER_MAC[] = {0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF};
#define LCD_ADDR  0x27
#define SDA_PIN   33
#define SCL_PIN   35

// ── Keypad ────────────────────────────────────────────────────────
const byte ROWS = 4, COLS = 4;
char keys[ROWS][COLS] = {
  {'1','2','3','A'},
  {'4','5','6','B'},
  {'7','8','9','C'},
  {'*','0','#','D'}
};
byte rowPins[ROWS] = {1, 2, 4, 6};
byte colPins[COLS] = {8, 10, 13, 14};
Keypad keypad = Keypad(makeKeymap(keys), rowPins, colPins, ROWS, COLS);

// ── LCD ───────────────────────────────────────────────────────────
LiquidCrystal_I2C lcd(LCD_ADDR, 16, 2);
bool   lcdOk  = false;
String prevL1 = "";
String prevL2 = "";

// ── ESPNow outbound packet (keypad → master) ──────────────────────
typedef struct __attribute__((packed)) {
  uint8_t protocol;
  uint8_t device_type;
  uint8_t seat;
  char    action[16];
  uint8_t extra;
} meeting_packet_t;

// ── ESPNow inbound packet (master → timer keeper) ─────────────────
// Timer state broadcast from master carrying server's live timer values
typedef struct __attribute__((packed)) {
  uint8_t  protocol;     // 0x4D
  uint8_t  msg_type;     // 0xF0 = timer state
  uint8_t  flags;        // bit0=active, bit1=running, bit2=expired
  uint16_t remaining;    // remaining seconds
  uint16_t total;        // total seconds
  uint8_t  donations;    // donation count
  char     speaker[16];  // speaker name
} timer_state_packet_t;

#define PROTOCOL_BYTE   0x4D
#define MSG_TIMER_STATE 0xF0
#define TYPE_TIMER      2

meeting_packet_t outPacket;
bool espnowReady = false;

// ── Server timer state (received via ESPNow from master) ──────────
struct {
  bool     active    = false;
  bool     running   = false;
  bool     expired   = false;
  uint16_t remaining = 0;
  uint16_t total     = 180;
  uint8_t  donations = 0;
  char     speaker[16] = {0};
  unsigned long lastUpdate = 0;
} serverTimer;

// ── Timer config received from server ─────────────────────────
struct {
  int default_seconds = 300;   // 5 minutes
  int extra_seconds   = 120;   // 2 minutes additional
} timerConfig;

// ── App state ─────────────────────────────────────────────────────
bool   overrideMode    = false;
String overrideInput   = "";
bool   pendingOverride = false;
unsigned long lastSend = 0;
unsigned long lastFlash = 0;
bool   flashOn = false;
bool   showingKeyMsg = false;       // true when showing a temporary key feedback msg
unsigned long keyMsgUntil = 0;
String keyMsgL1 = "", keyMsgL2 = "";

#define HOLD_BLOCK_MS  350
#define KEY_MSG_MS     1500         // how long to show key feedback before reverting to timer

// ── Helpers ───────────────────────────────────────────────────────
String fmtTime(int t) {
  if (t < 0) t = 0;
  char buf[8];
  snprintf(buf, sizeof(buf), "%d:%02d", t / 60, t % 60);
  return String(buf);
}

String lcd16(const String& s) {
  String r = s;
  while ((int)r.length() < 16) r += ' ';
  if ((int)r.length() > 16) r = r.substring(0, 16);
  return r;
}

void lcdShow(const String& l1, const String& l2) {
  if (!lcdOk) return;
  String s1 = lcd16(l1), s2 = lcd16(l2);
  if (s1 != prevL1) { lcd.setCursor(0, 0); lcd.print(s1); prevL1 = s1; }
  if (s2 != prevL2) { lcd.setCursor(0, 1); lcd.print(s2); prevL2 = s2; }
}

void showKeyMsg(const String& l1, const String& l2) {
  showingKeyMsg = true;
  keyMsgUntil   = millis() + KEY_MSG_MS;
  keyMsgL1 = l1; keyMsgL2 = l2;
  lcdShow(l1, l2);
}

// ── ESPNow receive (master → timer keeper) ────────────────────────
void onDataReceived(const esp_now_recv_info_t* recv_info,
                    const uint8_t* data, int len) {

  if (len < 2) return;
  if (data[0] != PROTOCOL_BYTE) return;

  // Timer config update from master (0xF1)
  if (data[1] == 0xF1 && len >= (int)sizeof(timer_state_packet_t)) {
    const timer_state_packet_t* pkt = (const timer_state_packet_t*)data;
    timerConfig.default_seconds = (int)pkt->remaining;
    timerConfig.extra_seconds   = (int)pkt->total;
    Serial.printf("[CFG] Timer config: %ds default, %ds extra\n",
                  timerConfig.default_seconds, timerConfig.extra_seconds);
    return;
  }

  // Timer state broadcast from master
  if (data[1] == MSG_TIMER_STATE && len >= (int)sizeof(timer_state_packet_t)) {
    const timer_state_packet_t* pkt = (const timer_state_packet_t*)data;
    serverTimer.active    = (pkt->flags & 0x01) != 0;
    serverTimer.running   = (pkt->flags & 0x02) != 0;
    serverTimer.expired   = (pkt->flags & 0x04) != 0;
    serverTimer.remaining = pkt->remaining;
    serverTimer.total     = pkt->total;
    serverTimer.donations = pkt->donations;
    memcpy(serverTimer.speaker, pkt->speaker, 16);
    serverTimer.speaker[15] = '\0';
    serverTimer.lastUpdate = millis();
    Serial.printf("[RX] timer: rem=%d run=%d exp=%d\n",
                  pkt->remaining, serverTimer.running, serverTimer.expired);
  }
}

// ── ESPNow send (keypad → master) ─────────────────────────────────
void onSent(const wifi_tx_info_t* info, esp_now_send_status_t status) {
  Serial.println(status == ESP_NOW_SEND_SUCCESS ? "  Delivered" : "  FAILED");
}

void sendAction(const char* action, uint8_t extra = 0) {
  if (millis() - lastSend < HOLD_BLOCK_MS) return;
  lastSend = millis();
  memset(outPacket.action, 0, sizeof(outPacket.action));
  strcpy(outPacket.action, action);
  outPacket.extra = extra;
  Serial.printf("[SEND] %s extra=%d\n", action, extra);
  uint8_t dest[6];
  USE_UNICAST ? memcpy(dest, MASTER_MAC, 6) : memset(dest, 0xFF, 6);
  esp_now_send(dest, (uint8_t*)&outPacket, sizeof(outPacket));
}

void sendOverride(int totalSeconds) {
  // Override bypasses debounce — it's always intentional
  uint8_t mins    = (uint8_t)(totalSeconds / 60);
  uint8_t secs_r  = (uint8_t)(totalSeconds % 60);
  memset(outPacket.action, 0, sizeof(outPacket.action));
  strcpy(outPacket.action, "override");
  outPacket.extra = mins;
  outPacket.seat  = secs_r;
  Serial.printf("[SEND] override %d sec (%dm%ds)\n", totalSeconds, mins, secs_r);
  uint8_t dest[6];
  USE_UNICAST ? memcpy(dest, MASTER_MAC, 6) : memset(dest, 0xFF, 6);
  esp_now_send(dest, (uint8_t*)&outPacket, sizeof(outPacket));
  lastSend = millis();
}

// ── Parse MMSS override input ─────────────────────────────────────
int parseMMSS(const String& s) {
  if (s.length() == 0) return 0;
  int val = s.toInt();
  if (s.length() <= 2) return val;
  int mins = val / 100, secs = val % 100;
  if (secs > 59) secs = 59;
  return mins * 60 + secs;
}

// ── Key handler ───────────────────────────────────────────────────
void handleKey(char key) {
  Serial.printf("[KEY] '%c'  override=%s\n", key, overrideMode ? "YES" : "no");

  // ── OVERRIDE MODE ────────────────────────────────────────────────
  if (overrideMode) {
    if (key >= '0' && key <= '9') {
      if ((int)overrideInput.length() < 4) overrideInput += key;
      lcdShow("Override: " + overrideInput + "_", "D=back  *=confirm");
      return;
    }
    if (key == 'D') {
      if (overrideInput.length() > 0) {
        overrideInput.remove(overrideInput.length() - 1);
        lcdShow("Override: " + overrideInput + "_", "D=back  *=confirm");
      } else {
        overrideMode = false;
        showKeyMsg("  Cancelled     ", "Returning...    ");
      }
      return;
    }
    if (key == '*') {
      if (overrideInput.length() == 0) {
        overrideMode = false;
        showKeyMsg("  Cancelled     ", "                ");
        return;
      }
      int secs = parseMMSS(overrideInput);
      if (secs <= 0) {
        lcdShow("Invalid time!   ", "*MMSS* e.g.*500*");
        delay(1800);
        lcdShow("Override: _     ", "D=back  *=confirm");
        overrideInput = "";
        return;
      }
      // Send override only — the server will activate the timer
      // Do NOT send activate — it would reset the time back to default
      sendOverride(secs);
      pendingOverride = true;
      showKeyMsg("Set: " + fmtTime(secs), "Press B to start");
      overrideMode  = false;
      overrideInput = "";
      return;
    }
    return;
  }

  // ── NORMAL MODE ──────────────────────────────────────────────────
  switch (key) {
    case 'A':
      if (pendingOverride) {
        sendAction("start");
        pendingOverride = false;
        showKeyMsg("  RUNNING...    ", "C=Pause  D=End  ");
      } else {
        sendAction("activate", 1);
        showKeyMsg("  ACTIVATED     ", "B=Start  D=End  ");
      }
      break;
    case 'B':
      sendAction("start");
      pendingOverride = false;
      showKeyMsg("  RUNNING...    ", "C=Pause  D=End  ");
      break;
    case 'C':
      sendAction("pause");
      showKeyMsg("  PAUSED        ", "B=Resume D=End  ");
      break;
    case 'D':
      sendAction("end");
      pendingOverride = false;
      showKeyMsg("  Timer Ended   ", "                ");
      break;
    case '#':
      sendAction("donate");
      showKeyMsg("  +Time Donated ", "                ");
      break;
    case '*':
      overrideMode  = true;
      overrideInput = "";
      lcdShow("Override: _     ", "D=back  *=confirm");
      break;
    default:
      break;
  }
}

// ── Update LCD from server timer state ───────────────────────────
void updateLCD() {
  // If showing a temporary key message, don't override it yet
  if (showingKeyMsg) {
    if (millis() < keyMsgUntil) return;
    showingKeyMsg = false;
    prevL1 = ""; prevL2 = "";  // force full redraw
  }

  if (overrideMode) return;  // override input is handling its own display

  if (!serverTimer.active ||
      millis() - serverTimer.lastUpdate > 3000) {
    // Timer not active or no recent update — show idle key guide
    lcdShow("CITY OF SULPHUR ", "A=Act B=Strt C=Pse");
    return;
  }

  // ── Expired — flash ───────────────────────────────────────────
  if (serverTimer.expired || serverTimer.remaining == 0) {
    unsigned long now = millis();
    if (now - lastFlash >= 400) {
      flashOn = !flashOn;
      lastFlash = now;
    }
    if (flashOn) {
      lcdShow("** TIME  UP! ** ", "   EXPIRED      ");
    } else {
      lcdShow("   0:00         ", "   EXPIRED      ");
    }
    return;
  }

  // ── Running or paused ─────────────────────────────────────────
  String line1 = fmtTime(serverTimer.remaining);

  // Pad time string to look bigger on line 1
  while ((int)line1.length() < 8) line1 = " " + line1;

  String line2;
  if (!serverTimer.running) {
    line2 = "  ** PAUSED **  ";
  } else if (serverTimer.remaining <= 10) {
    line2 = "!! LAST " + String(serverTimer.remaining) + " SEC !!";
  } else if (serverTimer.remaining <= 30) {
    line2 = "  << WARNING >> ";
  } else {
    // Show speaker name or running status
    String spk = String(serverTimer.speaker);
    if (spk.length() > 0 && spk != "null") {
      line2 = spk;
    } else {
      line2 = "    RUNNING     ";
    }
  }

  lcdShow(line1, line2);
}

// ── Setup ─────────────────────────────────────────────────────────
void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("\n=== Timer Keeper v1.0 ===");

  // LCD
  Wire.begin(SDA_PIN, SCL_PIN);
  delay(100);
  lcd.init();
  lcd.backlight();
  lcdOk = true;
  lcdShow("CITY OF SULPHUR ", "  Starting up...");

  // ESPNow
  WiFi.mode(WIFI_STA);
  WiFi.disconnect();
  esp_wifi_set_channel(1, WIFI_SECOND_CHAN_NONE);

  if (esp_now_init() != ESP_OK) {
    lcdShow(" ESPNow FAILED  ", " Check firmware ");
    return;
  }
  esp_now_register_send_cb(onSent);
  esp_now_register_recv_cb(onDataReceived);

  // Add broadcast peer for sending
  esp_now_peer_info_t peer = {};
  USE_UNICAST ? memcpy(peer.peer_addr, MASTER_MAC, 6) : memset(peer.peer_addr, 0xFF, 6);
  peer.channel = 1;
  peer.encrypt = false;
  esp_now_add_peer(&peer);

  // Outbound packet header
  outPacket.protocol    = PROTOCOL_BYTE;
  outPacket.device_type = TYPE_TIMER;
  outPacket.seat        = 0;
  outPacket.extra       = 0;

  espnowReady = true;
  delay(600);
  lcdShow("CITY OF SULPHUR ", "A=Act B=Strt C=Pse");
  Serial.println("Ready.");
}

// ── Loop ──────────────────────────────────────────────────────────
void loop() {
  if (!espnowReady) { delay(100); return; }

  // Update LCD from server state
  updateLCD();

  // Read keypad
  char key = keypad.getKey();
  if (key != NO_KEY) handleKey(key);

  delay(10);
}
