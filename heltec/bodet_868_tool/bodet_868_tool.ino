/*
  bodet_868_tool.ino  –  Scanner + Sniffer in einem Sketch

  Hardware: Heltec WiFi LoRa 32 V3 (ESP32-S3 + SX1262), 868-MHz-Variante
  Bibliotheken: RadioLib (8.x), ThingPulse "ESP8266 and ESP32 OLED driver for SSD1306"
  Board: "Heltec WiFi LoRa 32(V3)"   Serieller Monitor: 115200 Baud, Zeilenende "New Line"

  ---------------------------------------------------------------------------
  MODUS SCAN (Start)
    Läuft 863–870 MHz in 25-kHz-Schritten durch, merkt sich je Frequenz den
    Höchstwert. Display: Rauschen + Top 5, '*' = Kandidat (>15 dB über Rauschen).
  MODUS SNIFF
    Rastet auf die Präambel (Sync-Wort 0xAA 0xAA) ein und gibt jedes Paket als
    Hex-Zeile aus. Datenrate fest oder automatisch wechselnd (alle 8 s).

  PRG-Taste:
    kurz  (SCAN)  -> Peak-Hold zurücksetzen
    kurz  (SNIFF) -> nächste Datenrate (fest)
    lang  (>1,5 s)-> Modus wechseln. SCAN -> SNIFF übernimmt automatisch die
                     stärkste Kandidaten-Frequenz und startet mit 9600 bit/s.

  Befehle (serieller Monitor, Enter):
    scan          in den Scan-Modus
    sniff         in den Sniff-Modus (aktuelle Frequenz)
    r             Peak-Hold zurücksetzen (Scan)
    f 868.300     Frequenz in MHz setzen und Sniff starten  ("f=868.300" geht auch)
    b 9600        feste Datenrate in bit/s   (b 0 = Auto-Wechsel)
    l 64          Paketlänge in Bytes (8..255)
    t -100        RSSI-Schwelle in dBm für Pakete
    s             Status anzeigen

  Paketzeile:  PKT t=… f=868.300 br=9600 rssi=-72.5 len=64 hex=AA AA …
*/
#include <RadioLib.h>
#include <Wire.h>
#include <SSD1306Wire.h>

// ---- Heltec V3 Pins ----
SX1262 radio = new Module(8, 14, 12, 13);   // NSS, DIO1, RST, BUSY
#define OLED_SDA  17
#define OLED_SCL  18
#define OLED_RST  21
#define VEXT_CTRL 36
#define BTN_PRG   0
SSD1306Wire display(0x3c, OLED_SDA, OLED_SCL, GEOMETRY_128_64);

enum Mode { SCAN, SNIFF };
Mode mode = SCAN;

// ---- Scan ----
const float F_START = 863.0;
const float F_STOP  = 870.0;
const float F_STEP  = 0.025;
const int   N_CH    = (int)((F_STOP - F_START) / F_STEP + 0.5) + 1;
float peak[400];
unsigned long sweeps = 0;

// ---- Sniff ----
const uint32_t RATES[] = {2400, 4800, 9600, 19200, 38400, 50000, 100000};
const int N_RATES = sizeof(RATES) / sizeof(RATES[0]);
const unsigned long AUTO_PERIOD_MS = 8000;
float    freqMHz    = 868.300;
int      rateIdx    = 2;          // 9600
uint32_t fixedRate  = 9600;       // 0 = Auto
uint8_t  pktLen     = 64;
float    rssiThresh = -100.0;
unsigned long pktCount[N_RATES];
unsigned long pktOther = 0;
unsigned long lastSwitch = 0;
float lastRssi = 0;
String lastHex = "";
volatile bool rxFlag = false;

#if defined(ESP32)
  ICACHE_RAM_ATTR
#endif
void onRx(void) { rxFlag = true; }

// ======================================================================
//  Allgemein
// ======================================================================
void oledMsg(const char *a, const char *b = "") {
  display.clear();
  display.drawString(0, 0, a);
  display.drawString(0, 14, b);
  display.display();
}

uint32_t currentRate() { return fixedRate ? fixedRate : RATES[rateIdx]; }

uint32_t bwFor(uint32_t br) {
  if (br <= 9600)  return 58600;
  if (br <= 19200) return 78200;
  if (br <= 50000) return 156200;
  return 234300;
}

// ======================================================================
//  SCAN
// ======================================================================
void resetPeaks() {
  for (int i = 0; i < N_CH; i++) peak[i] = -200;
  sweeps = 0;
}

void enterScan() {
  mode = SCAN;
  radio.standby();
  radio.setBitRate(4800);
  radio.setRxBandwidth(58600);
  resetPeaks();
  Serial.println("\n# Modus: SCAN");
  oledMsg("Modus: SCAN");
}

void sweep() {
  for (int i = 0; i < N_CH; i++) {
    float f = F_START + i * F_STEP;
    radio.standby();
    radio.setFrequency((uint32_t)(f * 1000000.0f + 0.5f));
    radio.startReceive();
    delayMicroseconds(400);
    for (int k = 0; k < 15; k++) {
      float r = radio.getRSSI(false);
      if (r > peak[i]) peak[i] = r;
      delayMicroseconds(150);
    }
    if (digitalRead(BTN_PRG) == LOW) { rxFlag = false; return; }   // Taste sofort bedienen
  }
  rxFlag = false;      // im Scan-Modus keine Pakete auswerten
  sweeps++;
}

float analyse(int *top, int n) {
  static float tmp[400];
  for (int i = 0; i < N_CH; i++) tmp[i] = peak[i];
  for (int i = 1; i < N_CH; i++) {
    float v = tmp[i]; int j = i - 1;
    while (j >= 0 && tmp[j] > v) { tmp[j + 1] = tmp[j]; j--; }
    tmp[j + 1] = v;
  }
  float noise = tmp[N_CH / 2];
  bool used[400] = {false};
  for (int k = 0; k < n; k++) {
    int best = -1;
    for (int i = 0; i < N_CH; i++)
      if (!used[i] && (best < 0 || peak[i] > peak[best])) best = i;
    used[best] = true;
    top[k] = best;
  }
  return noise;
}

void scanReportSerial() {
  int top[8];
  float noise = analyse(top, 8);
  Serial.printf("\nRauschen ca. %.1f dBm | Top-Frequenzen:\n", noise);
  for (int k = 0; k < 8; k++) {
    int i = top[k];
    float d = peak[i] - noise;
    Serial.printf("  %.3f MHz  %6.1f dBm  (+%.1f dB)%s\n",
                  F_START + i * F_STEP, peak[i], d, d > 15 ? "  <-- Kandidat" : "");
  }
}

void scanReportOled() {
  int top[5];
  float noise = analyse(top, 5);
  char buf[32];
  display.clear();
  snprintf(buf, sizeof(buf), "SCAN %.0fdBm #%lu", noise, sweeps);
  display.drawString(0, 0, buf);
  for (int k = 0; k < 5; k++) {
    int i = top[k];
    float d = peak[i] - noise;
    snprintf(buf, sizeof(buf), "%s%.3f  %+.0f dB", d > 15 ? "*" : " ", F_START + i * F_STEP, d);
    display.drawString(0, 12 + k * 10, buf);
  }
  display.display();
}

// stärkste Frequenz, falls Kandidat (>15 dB), sonst -1
float bestCandidate() {
  int top[1];
  float noise = analyse(top, 1);
  if (peak[top[0]] - noise > 15) return F_START + top[0] * F_STEP;
  return -1;
}

// ======================================================================
//  SNIFF
// ======================================================================
void applySniff() {
  uint32_t br = currentRate();
  radio.standby();
  radio.setFrequency((uint32_t)(freqMHz * 1000000.0f + 0.5f));
  radio.setBitRate(br);
  radio.setFrequencyDeviation(br <= 9600 ? 5000 : br / 2);
  radio.setRxBandwidth(bwFor(br));
  radio.setDataShaping(RADIOLIB_SHAPING_NONE);
  radio.setEncoding(RADIOLIB_ENCODING_NRZ);
  radio.setWhitening(false);
  radio.setCRC(0);
  uint8_t sw[] = {0xAA, 0xAA};
  radio.setSyncWord(sw, 2);
  radio.setPreambleLength(16, 8);
  radio.fixedPacketLengthMode(pktLen);
  rxFlag = false;
  radio.startReceive();
}

void enterSniff() {
  mode = SNIFF;
  lastSwitch = millis();
  applySniff();
  Serial.println("\n# Modus: SNIFF");
}

void countPacket(uint32_t br) {
  for (int i = 0; i < N_RATES; i++) if (RATES[i] == br) { pktCount[i]++; return; }
  pktOther++;
}

void sniffOled() {
  char buf[32];
  display.clear();
  snprintf(buf, sizeof(buf), "SNIFF %.3f", freqMHz);
  display.drawString(0, 0, buf);
  snprintf(buf, sizeof(buf), "%lu bit/s %s", (unsigned long)currentRate(), fixedRate ? "fest" : "auto");
  display.drawString(0, 11, buf);
  unsigned long total = pktOther;
  for (int i = 0; i < N_RATES; i++) total += pktCount[i];
  snprintf(buf, sizeof(buf), "Pakete %lu RSSI %.0f", total, lastRssi);
  display.drawString(0, 22, buf);
  display.drawString(0, 33, lastHex.substring(0, 21));
  display.drawString(0, 44, lastHex.substring(21, 42));
  display.display();
}

void sniffLoop() {
  if (!fixedRate && millis() - lastSwitch > AUTO_PERIOD_MS) {
    lastSwitch = millis();
    rateIdx = (rateIdx + 1) % N_RATES;
    applySniff();
    Serial.printf("# -> br=%lu\n", (unsigned long)RATES[rateIdx]);
    sniffOled();
  }
  if (rxFlag) {
    rxFlag = false;
    uint8_t buf[256];
    int st = radio.readData(buf, pktLen);
    float rssi = radio.getRSSI(true);
    if ((st == RADIOLIB_ERR_NONE || st == RADIOLIB_ERR_CRC_MISMATCH) && rssi >= rssiThresh) {
      uint32_t br = currentRate();
      countPacket(br);
      lastRssi = rssi;
      String hex; char h[4];
      for (int i = 0; i < pktLen; i++) { snprintf(h, sizeof(h), "%02X ", buf[i]); hex += h; }
      lastHex = hex;
      Serial.printf("PKT t=%lu f=%.3f br=%lu rssi=%.1f len=%u hex=%s\n",
                    millis(), freqMHz, (unsigned long)br, rssi, pktLen, hex.c_str());
      sniffOled();
    }
    radio.startReceive();
  }
}

// ======================================================================
//  Bedienung
// ======================================================================
void showStatus() {
  Serial.printf("\n# Modus: %s | f=%.3f MHz, br=%lu bit/s (%s), len=%u, rssi>%.0f dBm\n",
                mode == SCAN ? "SCAN" : "SNIFF", freqMHz, (unsigned long)currentRate(),
                fixedRate ? "fest" : "Auto", pktLen, rssiThresh);
  Serial.print("# Pakete je Datenrate:");
  for (int i = 0; i < N_RATES; i++)
    Serial.printf(" %lu=%lu", (unsigned long)RATES[i], pktCount[i]);
  Serial.printf(" andere=%lu\n", pktOther);
}

// SCAN -> SNIFF mit stärkstem Kandidaten
void switchToSniffFromScan() {
  float c = bestCandidate();
  if (c > 0) {
    freqMHz = c;
    Serial.printf("# Kandidat uebernommen: %.3f MHz\n", c);
  } else {
    Serial.printf("# Kein Kandidat >15 dB, bleibe bei %.3f MHz\n", freqMHz);
  }
  enterSniff();
  showStatus();
  sniffOled();
}

void handleButton() {
  if (digitalRead(BTN_PRG) != LOW) return;
  unsigned long t0 = millis();
  bool longShown = false;
  while (digitalRead(BTN_PRG) == LOW) {
    if (!longShown && millis() - t0 > 1500) { oledMsg("Modus wechseln..."); longShown = true; }
    delay(10);
  }
  if (millis() - t0 > 1500) {                     // lang
    if (mode == SCAN) switchToSniffFromScan();
    else { enterScan(); }
  } else {                                         // kurz
    if (mode == SCAN) {
      resetPeaks();
      Serial.println("\nPeak-Hold zurueckgesetzt");
      oledMsg("Peak-Hold", "zurueckgesetzt");
    } else {
      rateIdx = (fixedRate ? (rateIdx + 1) : rateIdx) % N_RATES;
      fixedRate = RATES[rateIdx];
      applySniff();
      showStatus();
      sniffOled();
    }
  }
}

void handleSerial() {
  static String line;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\r') continue;
    if (c != '\n') { line += c; continue; }
    line.trim();
    if (line.length() == 0) { line = ""; continue; }

    String cmd = line;
    String arg = "";
    int sp = line.indexOf(' ');
    int eq = line.indexOf('=');
    int sep = (sp < 0) ? eq : (eq < 0 ? sp : min(sp, eq));
    if (sep > 0) { cmd = line.substring(0, sep); arg = line.substring(sep + 1); }
    arg.replace("=", ""); arg.replace(",", "."); arg.trim();
    cmd.toLowerCase();

    if (cmd == "scan") {
      enterScan();
    } else if (cmd == "sniff") {
      enterSniff(); showStatus(); sniffOled();
    } else if (cmd == "r") {
      resetPeaks(); Serial.println("\nPeak-Hold zurueckgesetzt");
    } else if (cmd == "f") {
      float f = arg.toFloat();
      if (f >= 850 && f <= 930) { freqMHz = f; enterSniff(); showStatus(); sniffOled(); }
      else Serial.println("# Frequenz ungueltig (850..930 MHz)");
    } else if (cmd == "b") {
      fixedRate = (uint32_t)arg.toInt();
      if (mode == SNIFF) applySniff();
      showStatus();
    } else if (cmd == "l") {
      int l = arg.toInt();
      if (l >= 8 && l <= 255) { pktLen = l; if (mode == SNIFF) applySniff(); }
      showStatus();
    } else if (cmd == "t") {
      rssiThresh = arg.toFloat(); showStatus();
    } else if (cmd == "s") {
      showStatus();
    } else {
      Serial.println("# Unbekannt. Befehle: scan, sniff, r, f, b, l, t, s");
    }
    line = "";
  }
}

// ======================================================================
void setup() {
  Serial.begin(115200);
  pinMode(BTN_PRG, INPUT_PULLUP);

  pinMode(VEXT_CTRL, OUTPUT);
  digitalWrite(VEXT_CTRL, LOW);
  delay(50);
  pinMode(OLED_RST, OUTPUT);
  digitalWrite(OLED_RST, LOW);  delay(20);
  digitalWrite(OLED_RST, HIGH); delay(20);
  display.init();
  display.flipScreenVertically();
  display.setFont(ArialMT_Plain_10);
  display.setTextAlignment(TEXT_ALIGN_LEFT);
  oledMsg("Bodet 868 Tool", "Starte...");

  delay(1000);
  Serial.println("# Bodet 868-MHz-Tool (Scan + Sniff)");

  radio.tcxoVoltage = RadioLibTCXOVoltage_t::Voltage1V8;
  ConfigFSK_t cfg;
  cfg.frequency          = RADIOLIB_UNIT_MEGA(868);
  cfg.bitRate            = 4800;
  cfg.frequencyDeviation = RADIOLIB_UNIT_KILO(5);
  cfg.receiverBandwidth  = 58600;
  cfg.power              = 10;   // wir senden nie
  cfg.preambleLength     = 16;
  int st = radio.beginFSK(cfg);
  if (st != RADIOLIB_ERR_NONE) {
    Serial.printf("# Funkchip-Fehler: %d\n", st);
    oledMsg("Funkchip-Fehler:", String(st).c_str());
    while (true) delay(1000);
  }
  radio.setIrqAction(onRx);
  for (int i = 0; i < N_RATES; i++) pktCount[i] = 0;
  enterScan();
}

void loop() {
  static unsigned long lastSerial = 0;
  handleSerial();
  handleButton();

  if (mode == SCAN) {
    sweep();
    scanReportOled();
    if (millis() - lastSerial > 5000) { lastSerial = millis(); scanReportSerial(); }
  } else {
    sniffLoop();
  }
}
