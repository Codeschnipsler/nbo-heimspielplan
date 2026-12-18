# heltec

Sketch für den Heltec WiFi LoRa 32 (V3), 868-MHz-Variante, um den Funk des
Bodet-Scorepads in der Halle zu finden und mitzulesen.

| Datei | Zweck |
|---|---|
| `bodet_868_tool/bodet_868_tool.ino` | Scanner + Sniffer in einem Sketch (die Version, die auf dem Heltec läuft) |

Der Sketch liegt in einem Ordner mit gleichem Namen, damit die Arduino IDE ihn
direkt öffnen kann.

## Einrichten (Arduino IDE)

1. Board-Paket „esp32“ von Espressif installieren, Board **Heltec WiFi LoRa 32(V3)** wählen.
2. Bibliotheken: **RadioLib** (Jan Gromes, 8.x) und **ESP8266 and ESP32 OLED driver
   for SSD1306 displays** (ThingPulse).
3. Hochladen. Serieller Monitor: 115200 Baud, Zeilenende „New Line“.

Antenne immer anschrauben, bevor das Board Strom bekommt.

## Bedienung

| PRG-Taste | im SCAN-Modus | im SNIFF-Modus |
|---|---|---|
| kurz | Höchstwerte löschen | nächste Datenrate |
| lang (> 1,5 s) | zu SNIFF, übernimmt die stärkste Kandidaten-Frequenz | zurück zu SCAN |

**SCAN** (Start): durchsucht 863–870 MHz in 25-kHz-Schritten. `*` = mehr als 15 dB
über dem Rauschen. Ein echter Sender in der Nähe liegt bei +30 dB und mehr;
+15 bis +20 dB ist meist nur Störung (z. B. vom Laptop am USB).

So messen: Scorepad aus, ein paar Durchläufe warten, PRG kurz. Scorepad ein und
bedienen. Was jetzt deutlich heraussticht und beim Ausschalten wieder verschwindet,
ist das Scorepad. Heltec dafür an der Powerbank betreiben, einige Meter vom Pad entfernt.

**SNIFF**: rastet auf das Sync-Wort `0xAA 0xAA` ein und gibt jedes Paket als Hex aus.
Datenrate durchprobieren, bis die Pakete regelmäßig aussehen.

Befehle im seriellen Monitor:

| Befehl | Wirkung |
|---|---|
| `scan` / `sniff` | Modus wechseln |
| `r` | Höchstwerte löschen |
| `f 868.300` | Frequenz setzen und SNIFF starten |
| `b 9600` | feste Datenrate (`b 0` = alle 8 s automatisch wechseln) |
| `l 64` | Paketlänge in Bytes (8–255) |
| `t -85` | nur Pakete ab dieser Signalstärke |
| `s` | Status, u. a. Pakete je Datenrate |

Paketzeile: `PKT t=… f=868.300 br=9600 rssi=-72.5 len=64 hex=AA AA …`
