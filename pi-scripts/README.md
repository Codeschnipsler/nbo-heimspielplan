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
| `overlay-update.service` | systemd-Dienst, der `update-overlay.sh` bei jedem Start des Pi ausführt | `/etc/systemd/system/overlay-update.service` |

## Einrichten auf dem Pi

```bash
cd /home/nbo
curl -fsSLO https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/update-overlay.sh
chmod +x update-overlay.sh
sudo curl -fsSL -o /etc/systemd/system/overlay-update.service https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/pi-scripts/overlay-update.service
sudo systemctl daemon-reload && sudo systemctl enable overlay-update.service
./update-overlay.sh && tail -n 3 update-overlay.log   # einmal von Hand testen
```

Weitere Sicherungen (z. B. Kiosk-Start, Companion-Export) kommen hier dazu.

**Keine Passwörter, Tokens oder Stream-Keys hier ablegen** – das Repo ist öffentlich.
