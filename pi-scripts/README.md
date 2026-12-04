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
| `overlay-update.service` | systemd-Dienst, der `update-overlay.sh` bei jedem Start des Pi ausführt (optional) | `/etc/systemd/system/overlay-update.service` |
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
| `update` | – | Overlay von GitHub holen, dann F5 |
| `maus` | – | Mauszeiger kurz bewegen, damit Firefox ihn ausblendet (per `wlrctl`, auf der Stream-Taste) |

## Wiederherstellung (neue SD-Karte)

```bash
cd /home/nbo
for f in taste.sh update-overlay.sh github-sichern.sh; do
  curl -fsSLO https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/$f
done
chmod +x taste.sh update-overlay.sh github-sichern.sh
./update-overlay.sh                     # overlay-roi.html holen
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
