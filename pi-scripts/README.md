# pi-scripts

Sicherungen der Skripte und Einstellungen vom Raspberry Pi in der Halle
(Benutzer `nbo`, Dateien in `/home/nbo`).

Der Pi zeigt im Firefox-Kiosk `overlay-roi.html` an (die aktuelle Version liegt
im Hauptordner des Repos). Gesteuert wird über Bitfocus Companion, das Tasten
per `taste.sh` an den Kiosk schickt.

| Datei | Zweck | Ort auf dem Pi |
|---|---|---|
| `taste.sh` | schickt Tastendrücke (per `wtype`) an das Overlay, aufgerufen von Companion | `/home/nbo/taste.sh` |
| `update-overlay.sh` | holt beim Start die neueste `overlay-roi.html` von GitHub; ersetzt die lokale Datei nur, wenn die neue heil ist, und behält 3 Sicherungen (`.bak1`–`.bak3`) | `/home/nbo/update-overlay.sh` |
| `overlay-update.service` | systemd-Dienst, der bei jedem Start des Pi `overlay-roi.html` und `overlay-roi-2.html` (Kamera-Backup) aktualisiert (optional) | `/etc/systemd/system/overlay-update.service` |
| `kamera-einstellen.sh` | stellt die USB-Kamera fürs Kamera-Backup fest ein (Belichtung, Fokus, 50 Hz), siehe unten | `/home/nbo/kamera-einstellen.sh` |
| `scorepad-empfaenger.py` | empfängt die Basketball-Daten des Bodet Scorepad (Port 4001) und stellt sie als JSON bereit (`http://localhost:8090/status.json`), siehe unten | `/home/nbo/scorepad-empfaenger.py` |
| `scorepad-empfaenger.service` | startet den Empfänger automatisch | `/etc/systemd/system/scorepad-empfaenger.service` |
| `scorepad-test.py` | spielt einen Scorepad nach (zum Testen ohne Pult) | beliebig |
| `github-sichern.sh` | lädt Dateien vom Pi direkt hierher nach `pi-scripts/` (über die GitHub-API, ohne git) | `/home/nbo/github-sichern.sh` |

## Dateien vom Pi hierher sichern

Einmalig: Skript holen und einen Token hinterlegen (GitHub → Settings → Developer settings →
Fine-grained tokens → nur dieses Repository, „Contents: Read and write“). Der Token bleibt nur auf dem Pi.

```bash
cd /home/nbo
curl -fsSLO https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/github-sichern.sh
chmod +x github-sichern.sh
nano ~/.github-token && chmod 600 ~/.github-token     # Token einfügen, speichern
```

Danach jederzeit:

```bash
./github-sichern.sh taste.sh                 # eine Datei
./github-sichern.sh taste.sh update-overlay.sh   # mehrere
```

Unveränderte Dateien werden übersprungen. Sieht eine Datei nach Zugangsdaten aus, fragt das Skript vor dem Hochladen nach.

## Einrichten auf dem Pi

```bash
cd /home/nbo
curl -fsSLO https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/update-overlay.sh
chmod +x update-overlay.sh
sudo curl -fsSL -o /etc/systemd/system/overlay-update.service https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/overlay-update.service
sudo systemctl daemon-reload && sudo systemctl enable overlay-update.service
./update-overlay.sh && tail -n 3 update-overlay.log   # einmal von Hand testen
```

## Companion-Taste „Overlay Update“

`taste.sh update` holt die neueste `overlay-roi.html` (wartet höchstens 15 s auf Netz)
und lädt die Seite danach neu (F5). Ohne Netz bleibt die lokale Version.

In Companion: Aktion „Generic: Run shell path“, Befehl
`sudo -n -u nbo /home/nbo/taste.sh update`. Nicht mitten im Spiel drücken.

## Tasten in taste.sh

| Argument | Taste | Wirkung |
|---|---|---|
| `overlay` | b | Scoreboard an/aus |
| `alles` | Shift+B | alles an/aus |
| `neu` | a | Spiel neu wählen |
| `weiter` / `zurueck` | g / Shift+G | nächstes / voriges Spiel |
| `kalib` | d | Kalibrierung |
| `saum-minus` / `saum-plus` | [ / ] | Saum kleiner / größer |
| `element` | n | nächstes Element (Kalibrierung) |
| `musik` | m | Musik |
| `wurfuhr` | w | Wurfuhr |
| `sponsor` | x | Banner |
| `quelle` | s | Quelle |
| `links` `rechts` `hoch` `runter` | Pfeile | verschieben (Kalibrierung) |
| `breiter` / `schmaler` | Strg+→ / Strg+← | Breite (Kalibrierung) |
| `neuladen` | F5 | Seite neu laden |
| `update` | – | Overlay und Kamera-Backup von GitHub holen, dann F5 |
| `umschalten` | u | Ausweichseite `overlay-roi-2.html` (nur Kamera/Scorepad) ↔ `overlay-roi.html`; holt sie, falls sie fehlt |
| `datenquelle` | q | Quelle der Zahlen wechseln: Scorepad → Kamera → HDMI (wird gemerkt) |
| `foto` | f | Kamerabild als PNG in `~/Downloads` |
| `ecken` | s | wie `quelle`: Ziel → Quelle HDMI → Quelle Kamera → Ecken der Tafel |
| `kamera` | – | `kamera-einstellen.sh`: Belichtung/Fokus fest |
| `heller` / `dunkler` | – | Belichtung der Kamera länger / kürzer |
| `maus` | – | Mauszeiger kurz bewegen, damit Firefox ihn ausblendet (per `wlrctl`, auf der Stream-Taste) |

## Datenquellen: Scorepad, USB-Kamera, HDMI-Grabber

`overlay-roi.html` holt die Zahlen (Punkte, Zeit, Periode, Wurfuhr, Fouls) aus einer von
drei Quellen. Gewechselt wird **nur von Hand** mit Taste **Q** (Companion: `datenquelle`):

1. **Scorepad** – Daten direkt vom Bodet-Pult über `scorepad-empfaenger.py` (siehe unten). Standard.
2. **USB-Kamera** auf die Anzeigetafel – das Bild wird entzerrt, die LED-Ziffern freigestellt.
   Die Wurfuhr steht nicht auf der Tafel; bei dieser Quelle ist sie ausgeblendet (wie Taste W).
3. **HDMI-Grabber** – Ausschnitte aus dem Bodet-Videobild (wie bisher, unverändert).

Q wechselt Scorepad → Kamera → HDMI → Scorepad. Die Wahl wird gemerkt, auch über einen
Neustart. Liefert die gewählte Quelle gerade nichts, steht das beim Umschalten dabei. Im
Kalibrier-Modus (D) zeigt die Hilfe, welche Quelle aktiv ist und welche Bild bzw. Daten haben.
Wer doch automatisch umschalten will: `overlay-roi.html?quelle=auto` (Scorepad, sonst Kamera,
sonst HDMI).

Kamera und Grabber laufen gleichzeitig. Die Seite erkennt den Grabber am Gerätenamen
(„USB3.0 HD Video Capture“ usw.) und nimmt als Kamera eine Webcam. Stimmt die Zuordnung
nicht: im Kalibrier-Modus die Quelle wählen (S, siehe unten) und **C** drücken, bis das
richtige Gerät kommt – wird gemerkt.

**Einmalig auf dem Pi** (Terminal oder SSH, als `nbo`):

```bash
cd /home/nbo
for f in taste.sh update-overlay.sh kamera-einstellen.sh; do
  curl -fsSLO https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/$f
done
chmod +x taste.sh update-overlay.sh kamera-einstellen.sh
sudo apt install -y v4l-utils
./taste.sh update
```

In Companion neue Tasten anlegen (Aktion „Generic: Run shell path“), mindestens:
`sudo -n -u nbo /home/nbo/taste.sh datenquelle` und `sudo -n -u nbo /home/nbo/taste.sh kamera`.
Praktisch außerdem `foto`, `heller`, `dunkler`.

**USB-Kamera in der Halle einrichten:**

1. USB-Kamera an den Pi, so aufstellen, dass sie die ganze Tafel möglichst gerade
   und formatfüllend sieht. Nicht mehr bewegen.
2. Taste **kamera**: Belichtung fest, Fokus unendlich, 50 Hz. Zu hell oder zu dunkel:
   **heller** / **dunkler**.
3. **D** (Kalibrier-Modus), dann **S** dreimal bis „ECKEN“: die vier Ecken der Tafel im
   großen Kamerabild anklicken (oben links, oben rechts, unten rechts, unten links),
   oder mit **N** und den Pfeiltasten setzen. **H** blendet die Hilfe aus, falls sie stört.
4. **S** noch zweimal bis „QUELLE KAMERA“: unten rechts erscheint die Tafel gerade. Mit **N**
   das Element wählen, mit Pfeilen / Strg+Pfeilen / + / - den gelben Rahmen auf die
   Ziffern legen. Falsche Kamera: hier **C**.
5. Die Ziffern werden automatisch freigestellt (Schwelle „auto“). Bleibt Rauschen
   stehen oder fehlen Segmente: **]** / **[** stellt die Schwelle des gewählten
   Elements fest ein. **K** wechselt das Freistellen (hell → Farbe → aus).
6. Zum Prüfen **Q** bis „USB-Kamera“, danach wieder bis „Scorepad“.
7. **P** sichert die ganze Kalibrierung (Grabber und Kamera) als `kalibrierung.js` in
   `~/Downloads`; neben `overlay-roi.html` legen. **D** beendet die Kalibrierung.

Die Modi von **S**: Ziel (Platz im Overlay) → Quelle HDMI (Ausschnitt im Grabber-Bild)
→ Quelle Kamera (Ausschnitt in der entzerrten Tafel) → Ecken der Tafel. **[ ]** und **K**
wirken je nach Modus auf den Grabber oder die Kamera.

Flackern die Ziffern (LED-Tafeln werden gemultiplext): erst **heller** (längere
Belichtung), sonst die Seite mit `?halten=2` aufrufen. Taste **F** speichert ein
Kamerabild (`~/Downloads/kamerabild-….png`); damit lassen sich die Ausschnitte auch
am Laptop einstellen: `overlay-roi.html?bild=kamerabild-….png&debug=1` (über
GitHub Pages oder einen lokalen Webserver öffnen, nicht als Datei).

`overlay-roi-2.html` (nur Kamera und Scorepad, eigene Kalibrierung) bleibt als
Ausweichseite erhalten: Taste **U** bzw. **umschalten** wechselt hin und zurück.
Eine dort schon gemachte Kamera-Kalibrierung übernimmt `overlay-roi.html` beim ersten Start.

## Scorepad-Daten direkt (`scorepad-empfaenger.py`)

Der Bodet Scorepad (nur das Haupt-Bedienpult) kann den Spielstand über seine
Netzwerkbuchse senden (Bodet-Handbuch 608264A „Network output and protocols“).
`scorepad-empfaenger.py` nimmt die Daten auf dem Pi an. `overlay-roi.html` zeigt die
Zahlen dann als Text an (Standardquelle; mit **Q** von Hand auf Kamera oder HDMI wechseln).

```
Scorepad ──Kabel── Reiserouter (Repeater)  ))) Hallen-WLAN )))  Modem ──Kabel── Pi
```

**Pi einrichten** (einmalig):

```bash
cd /home/nbo
for f in scorepad-empfaenger.py scorepad-test.py; do
  curl -fsSLO https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/$f
done
chmod +x scorepad-empfaenger.py scorepad-test.py
sudo curl -fsSL -o /etc/systemd/system/scorepad-empfaenger.service https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/scorepad-empfaenger.service
sudo systemctl daemon-reload && sudo systemctl enable --now scorepad-empfaenger.service
python3 scorepad-test.py --takt 3     # Test: simuliertes Spiel, Ergebnis unter http://localhost:8090/
```

Der Pi braucht im Hallennetz eine **feste IP-Adresse** (im Modem „immer dieselbe
Adresse zuweisen“). Kontrollseite vom Handy aus: `http://<Pi-Adresse>:8090/`.

**Scorepad einrichten** (Haupt-Bedienpult): Startbildschirm → Menü → *Technician menu*
(Techniker-Code: Bodet-Handbuch, Seite 3) → *Communication protocols* → *+ Create*, Name z. B. „Overlay Pi“ →
Protokolltyp wählen, **IP-Adresse des Pi** und **Port 4001** eintragen → Test: grünes
Rechteck = verbunden, orange = keine Verbindung → speichern → **Protokoll in der Liste
aktivieren** (ohne Aktivierung sendet das Pult nichts) → Sportart starten. Die Adresse des
Pultes unter *Local network* auf DHCP stellen (war ab Werk fest `192.168.0.100`).
Getestet am 18.12.2026 mit dem Pult der Halle: Zeit, Periode, Punkte, Fouls und Wurfuhr
kommen an. Bei stehender Uhr sendet das Pult nichts; die Verbindung bleibt aber offen.

**Reiserouter** (z. B. GL.iNet „Mango“/„Opal“): Modus „Repeater“, mit dem Hallen-WLAN
verbinden, Scorepad per Kabel an den LAN-Anschluss. Das Hallen-WLAN darf kein Gast-WLAN
mit Client-Isolierung sein, sonst erreicht der Scorepad den Pi nicht (vorher prüfen:
ein Handy im Hallen-WLAN muss `http://<Pi-Adresse>:8090/` öffnen können).

**Was das Pult sendet** (ausgewertet am Mitschnitt vom 19.12.2026, NBO – Eimsbüttel, 0 Fehler):

| Telegramm | Inhalt |
|---|---|
| 18 | Spielzeit, Periode, Auszeiten. Statusbits: 0 = **Pausen-Countdown** (vor dem Spiel, 2:00 zwischen den Perioden, 15:00 Halbzeit), 1 = Uhr steht, 2 = Hupe, 4 = letzte Minute mit Zehnteln |
| 36 | Zehntel in der letzten Minute |
| 50 | Wurfuhr |
| 30 | Punkte |
| 31 | Teamfouls und letztes Einzelfoul (Nummer, Anzahl) |
| 19 | Auszeit-Countdown 60 → 0; Zeichen 3/4 = Auszeiten Heim/Gast, die Ziffer der Mannschaft mit der Auszeit blinkt |
| 20 | Uhrzeit des Pultes (jede Minute) |
| 98 / 99 | Mannschaftsnamen (Latin-1, mit Umlauten) |
| 37 / 38 | Trikotnummern auf dem Spielberichtsbogen, Heim / Gast |
| 33 / 34 | Fouls je Spieler, Heim / Gast (12 Plätze) |
| 32, 56, 60 | Spielerlisten bzw. unklar, noch nicht ausgewertet |

Daraus leitet der Empfänger in `status.json` ab: `phase` (`vor_spiel`, `spiel`, `pause`, `halbzeit`,
`ende`), `pause`, `uhrzeit` und `auszeit_laeuft`. Ein eigenes Signal „Halbzeit“ sendet das Pult nicht;
die Halbzeit ist die Pause, deren Countdown bei 5 Minuten oder mehr beginnt. Das Spielende sendet das Pult
ebenfalls nicht eigens: Am Ende jeder Periode steht 0,0 mit Hupe; folgt noch eine Periode, startet
etwa 2 s später der Pausen-Countdown. Als Ende gilt deshalb: ab Periode 4 (oder Verlängerung) 0,0,
ungleicher Spielstand und 5 s lang keine Pause – so passt es auch für die U12 mit Achteln.

**Im Overlay** (Quelle Scorepad) erscheint die Phase automatisch in der Zeit-Zelle, in Petrol statt
der Periode: **PREGAME** mit dem Countdown zum Anpfiff, **TIMEOUT** mit den Sekunden der Auszeit,
**PAUSE** und **HALFTIME** mit dem Pausen-Countdown, **END** nach dem Spiel. In allen diesen Phasen ist
die Wurfuhr ausgeblendet (ihr Kasten wird zum schmalen Petrol-Streifen wie links, wie mit Taste W). Ausschalten: `overlay-roi.html?phasen=aus`.

**Timeout-Balken wie bei der Liga:** Bei einer Auszeit fährt über dem Scoreboard ein Balken auf (vom
linken Streifen bis zum Ende der Zeit-Zelle) mit **TIMEOUT** in Petrol (mit Lichtlauf) und dem Namen der
Mannschaft, die die Auszeit genommen hat; nach der Auszeit fährt er wieder zu. Die Mannschaft erkennt der
Empfänger an der blinkenden Auszeit-Ziffer (`auszeit_team` in status.json). Ausschalten: `?timeoutbalken=aus`.

**Foul-Balken:** Nach jedem Foul fährt am rechten Bildrand (bündig mit dem Banner oben) ein Balken von
rechts auf, so hoch wie das Scoreboard und aufgebaut wie dessen linker Teil, nur gespiegelt: oben **FOUL** und die Mannschaft, unten die Trikotnummer
und die Fouls des Spielers als fünf Kästchen (das 5. rot). Das Pult zeigt das letzte Foul im Telegramm 31
etwa 6 s lang (`letztes_foul` in status.json), der Balken steht mindestens 5 s. Ausschalten: `?foulbalken=aus`.
Wer einen Korb erzielt, sendet das Pult nicht (die Punkte werden nur pro Mannschaft erfasst).

**Hallenmikro automatisch:** Der Empfänger ruft bei jedem Phasenwechsel `taste.sh mikro-aus`
(PREGAME, TIMEOUT, PAUSE, HALFTIME, END) bzw. `taste.sh mikro-an` (Spiel) auf – nur beim Wechsel,
von Hand Umgeschaltetes bleibt also bis zum nächsten Wechsel so. `taste.sh` nutzt dafür die vorhandene Companion-Taste **„Hallen Micro“** (Seite 1, Zeile 2, Spalte 4;
Schritt 1 = ATEM-Makro 2 „HallenMic ein“, Schritt 2 = Makro 4 „HallenMic aus“): Über die
HTTP-Schnittstelle von Companion (auf dem Pi, Port 8000) setzt es erst den passenden Schritt und drückt
dann. So schaltet es sicher in die richtige Richtung, und von Hand geht es mit derselben Taste weiter –
der nächste Druck schaltet um.

**YouTube-Kanal automatisch:** Das Overlay meldet alle 5 s sein gewähltes Spiel an den Empfänger
(`/spiel`). Spiele der 1. Damen (D1) gehen auf den DBB-Kanal, alle anderen auf Harrys Kanal. Ändert
sich das, ruft der Empfänger `taste.sh kanal-d1` bzw. `taste.sh kanal-harry`; die drücken die
Companion-Taste „D1 Liga“ (1/0/2, oben Mitte) bzw. „NBO (Harrys Kanal)“ (1/0/0, oben links), die die
ATEM-Makros „Youtube_DBB“ bzw. „Youtube_Harry“ ausführen. **Nur ohne laufenden Stream:** vorher fragt
taste.sh bei Companion die Variable `stream_active` der ATEM-Verbindung (`Atem_Pro_Mini`) ab; nur bei
„false“ wird gedrückt, sonst alle 30 s erneut versucht (also auch nach Stream-Ende). Fehlt die Variable
(älteres ATEM-Modul) oder ist Companion nicht erreichbar, wird nie gedrückt. Von Hand umschalten geht
jederzeit mit den Tasten; die Automatik drückt erst wieder, wenn ein Spiel der anderen Art gewählt
wird (oder nach einem Neustart des Empfängers). Abschalten: `taste.sh kanal-auto` (noch einmal = wieder
an). Die Kontrollseite zeigt „YouTube-Kanal: …“.

Anderer Ort oder vertauschte Schritte: in `taste.sh` `MIKRO_TASTE`, `MIKRO_AN_SCHRITT`, `MIKRO_AUS_SCHRITT`. Prüfen:
`/home/nbo/taste.sh mikro-aus` und `mikro-an`. Automatik aus/an: `taste.sh mikro-auto` (z. B. als
Companion-Taste). In `journalctl -u scorepad-empfaenger` und im Log steht jeder Schaltvorgang.

**Aufzeichnung:** Der Dienst schreibt alles, was der Scorepad sendet, nach
`/home/nbo/scorepad-logs/` – pro Tag `scorepad-JJJJ-MM-TT.log` (lesbar: Uhrzeit, Telegrammnummer,
Statusbits, Inhalt; nur Änderungen; unbekannte Telegramme mit „NEU“) und `scorepad-JJJJ-MM-TT.bin`
(roh, zum Nachspielen mit `scorepad-test.py --datei`). Ein Spiel sind wenige MB.

Dazu schreibt er den **Datenstrom der Liga-Grafikseite** (live.dbbl-data.de) mit:
`liga-JJJJ-MM-TT.jsonl`, eine JSON-Zeile pro Änderung (schneller Poll jede Sekunde, Grafik-Felder wie
Teamstatistik und Spielerin alle 3 s; ohne gewähltes Spiel nur alle 15 s). Den Token liest er aus
`/home/nbo/liga-token` oder, wenn es die Datei nicht gibt, aus der `url` in `overlay-roi.html`.
Abschalten: `--liga aus`. Die Kontrollseite zeigt „Liga-Daten: erreichbar · Spiel gewählt · n Zeilen“.

**Grundsatz:** Alles im Overlay muss mit den Daten des Scorepads allein funktionieren. Den Liga-Datenstrom
gibt es nur bei Spielen der 2. DBBL; er darf Einblendungen nur ergänzen (z. B. den Namen zur
Trikotnummer), nie Voraussetzung sein. Ohne Liga-Daten wird nur alle 15 s nachgefragt, sonst ändert sich nichts.

**Fehlersuche:** `journalctl -u scorepad-empfaenger -f` zeigt Verbindungen. Mitschnitt für
später: Dienst stoppen, `python3 scorepad-empfaenger.py --mitschnitt spiel.bin` starten;
nachspielen mit `python3 scorepad-test.py --datei spiel.bin`. Im Overlay wechselt **Q**
die Datenquelle (Scorepad → Kamera → HDMI); die Hilfe (H) im Kalibrier-Modus zeigt den
Scorepad-Status.

Teamfouls zeigt das Overlay bei Scorepad-Daten wie die Liga-Vorlage als fünf Kästchen
(pro Foul eins im Akzent, ab dem 5. Foul der fünfte in Signalrot); als Zahl mit
`overlay-roi.html?foulart=zahl`. Die Wurfuhr wird bei 5 Sekunden und weniger orange (`#c94e0a`).
Die Periode steht als P1, P2 … (auch die Achtel der U12), die Verlängerung als OT, in Petrol.

Ausgewertet werden (Basketball): Spielzeit (in der letzten Minute mit Zehnteln), Periode,
Punkte, Teamfouls, Auszeiten, Wurfuhr, Hupe, Mannschaftsnamen. Das Handbuch liegt als
Kopie im Projekt [tomkohler/Panel2Net](https://github.com/tomkohler/Panel2Net); der Link
bei Bodet ist nicht mehr erreichbar.

## Wiederherstellung (neue SD-Karte)

```bash
cd /home/nbo
for f in taste.sh update-overlay.sh github-sichern.sh kamera-einstellen.sh; do
  curl -fsSLO https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/$f
done
chmod +x taste.sh update-overlay.sh github-sichern.sh kamera-einstellen.sh
./update-overlay.sh                     # overlay-roi.html holen
./taste.sh update                       # holt auch overlay-roi-2.html (Kamera-Backup)
```

Dann noch die sudoers-Regel, damit Companion `taste.sh` als `nbo` starten darf
(`sudo visudo -f /etc/sudoers.d/companion-taste`, Stand 04.12.2026):

```
companion ALL=(nbo) NOPASSWD: /home/nbo/taste.sh
```

Danach die Companion-Tasten aus dem Export wieder einspielen (Companion → Import/Export).

## Companion-Export (Stand 04.12.2026, Companion 4.2.1)

Derselbe vollständige Export in drei Formaten:

| Datei | Format | Zweck |
|---|---|---|
| `companion-export.companionconfig` | gzip-gepacktes JSON | zum Einspielen (Companion → Import/Export) |
| `companion-export.json` | JSON | lesbar, gleicher Inhalt |
| `companion-export.yaml` | YAML | lesbar, gleicher Inhalt |

Nach jeder Änderung an den Companion-Tasten neu exportieren und hier ersetzen.

Weitere Sicherungen (z. B. Kiosk-Start) kommen hier dazu.

**Keine Passwörter, Tokens oder Stream-Keys hier ablegen** – das Repo ist öffentlich.
