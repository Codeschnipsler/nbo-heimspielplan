# pi-scripts

Sicherungen der Skripte und Einstellungen vom Raspberry Pi in der Halle
(Benutzer `nbo`, Dateien in `/home/nbo`).

Der Pi zeigt im Firefox-Kiosk `overlay-roi.html` an (die aktuelle Version liegt
im Hauptordner des Repos). Gesteuert wird über Bitfocus Companion, das Tasten
per `taste.sh` an den Kiosk schickt.

| Datei | Zweck | Ort auf dem Pi |
|---|---|---|
| `taste.sh` | schickt Tastendrücke (per `wtype`) an das Overlay, aufgerufen von Companion | `/home/nbo/taste.sh` |

Weitere Sicherungen (z. B. Kiosk-Start, Companion-Export) kommen hier dazu.

**Keine Passwörter, Tokens oder Stream-Keys hier ablegen** – das Repo ist öffentlich.
