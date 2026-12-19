#!/bin/bash
# Stellt die USB-Kamera für das Kamera-Backup (overlay-roi-2.html) fest ein:
# feste Belichtung (LED-Tafeln flackern sonst), fester Fokus (unendlich), Netzfrequenz 50 Hz.
# Erst ausführen, wenn overlay-roi-2.html die Kamera geöffnet hat (manche Kameras setzen beim Öffnen zurück).
#
#   kamera-einstellen.sh            Belichtung fest (zuletzt benutzter Wert, sonst 200 = 20 ms), Fokus, 50 Hz
#   kamera-einstellen.sh plus       Belichtung länger  (heller, Faktor 1,4)
#   kamera-einstellen.sh minus      Belichtung kürzer  (dunkler, Faktor 1/1,4)
#   kamera-einstellen.sh 300        Belichtung fest auf 300 (Einheit meist 0,1 ms -> 30 ms)
#   kamera-einstellen.sh auto       Belichtung und Fokus wieder automatisch
#   kamera-einstellen.sh liste      Kameras und ihre Regler anzeigen
#
# Benötigt einmalig: sudo apt install v4l-utils
# Kamera wählen (sonst automatisch: erste USB-Kamera, die kein HDMI-Grabber ist):
#   KAMERA=/dev/video2 kamera-einstellen.sh      oder      KAMERA_NAME=C920 kamera-einstellen.sh

STAND="${KAMERA_STAND:-/home/nbo/.kamera-belichtung}"   # merkt sich die zuletzt gesetzte Belichtung
START=200                                           # 20 ms = 1/50 s: passt zum 50-Hz-Licht und zu gemultiplexten LEDs
GRABBER='capture|hdmi|grabber|ms2109|ms2130|macrosilicon|cam link|usb3.0 hd video|av to usb|345f:2109|usb vid'

command -v v4l2-ctl >/dev/null || { echo "v4l2-ctl fehlt: sudo apt install v4l-utils"; exit 1; }

# --- Kamera finden ---
finde_kamera() {
  # v4l2-ctl --list-devices: Kopfzeile "Name (usb-...):", darunter eingerückt /dev/videoN
  v4l2-ctl --list-devices 2>/dev/null | awk -v name="${KAMERA_NAME:-}" -v grab="$GRABBER" '
    /^[^ \t]/ { kopf = $0; frei = (kopf ~ /usb-/) && (tolower(kopf) !~ grab) && (name == "" || index(tolower(kopf), tolower(name)) > 0); erst = 1; next }
    /\/dev\/video/ { if (frei && erst) { gsub(/[ \t]/, ""); print; exit } erst = 0 }'
}
DEV="${KAMERA:-$(finde_kamera)}"

if [ "${1:-}" = "liste" ]; then
  v4l2-ctl --list-devices
  [ -n "$DEV" ] && { echo "=== Regler von $DEV ==="; v4l2-ctl -d "$DEV" --list-ctrls-menus; }
  exit 0
fi
[ -n "$DEV" ] || { echo "Keine USB-Kamera gefunden (HDMI-Grabber werden übersprungen). 'kamera-einstellen.sh liste' zeigt alle Geräte."; exit 1; }

REGLER="$(v4l2-ctl -d "$DEV" --list-ctrls 2>/dev/null)"
hat()  { grep -qE "^[[:space:]]*$1[[:space:]]" <<<"$REGLER"; }
wert() { grep -E "^[[:space:]]*$1[[:space:]]" <<<"$REGLER" | grep -oE "$2=-?[0-9]+" | head -1 | cut -d= -f2; }
setze() {
  if v4l2-ctl -d "$DEV" -c "$1=$2" 2>/dev/null; then echo "  $1 = $2"; else echo "  $1 = $2 ging nicht"; fi
}
# Neue Kernel heißen anders als alte: erster vorhandener Name gilt
erster() { for n in "$@"; do hat "$n" && { echo "$n"; return; }; done; }
AUTO_BEL=$(erster auto_exposure exposure_auto)
BEL=$(erster exposure_time_absolute exposure_absolute)
AUTO_FOK=$(erster focus_automatic_continuous focus_auto)
PRIO=$(erster exposure_dynamic_framerate exposure_auto_priority)

echo "Kamera: $DEV ($(v4l2-ctl -d "$DEV" --info 2>/dev/null | sed -n 's/^[[:space:]]*Card type[[:space:]]*: //p'))"

if [ "${1:-}" = "auto" ]; then
  [ -n "$AUTO_BEL" ] && setze "$AUTO_BEL" 3        # 3 = Aperture Priority (automatisch)
  [ -n "$AUTO_FOK" ] && setze "$AUTO_FOK" 1
  exit 0
fi

# Netzfrequenz 50 Hz gegen Streifen vom Hallenlicht
hat power_line_frequency && setze power_line_frequency 1
# Bildrate nicht von der Belichtung drosseln lassen
[ -n "$PRIO" ] && setze "$PRIO" 0
# Fokus fest auf unendlich (die Tafel ist weit weg); FOKUS=... überschreibt
if [ -n "$AUTO_FOK" ]; then setze "$AUTO_FOK" 0; fi
hat focus_absolute && setze focus_absolute "${FOKUS:-$(wert focus_absolute min)}"

# Belichtung
if [ -z "$AUTO_BEL" ] || [ -z "$BEL" ]; then echo "  Diese Kamera hat keine einstellbare Belichtung."; exit 0; fi
MIN=$(wert "$BEL" min); MAX=$(wert "$BEL" max)
ALT=$(cat "$STAND" 2>/dev/null); [[ "$ALT" =~ ^[0-9]+$ ]] || ALT=$START
case "${1:-}" in
  plus)  NEU=$(( ALT * 14 / 10 + 1 )) ;;
  minus) NEU=$(( ALT * 10 / 14 )) ;;
  "")    NEU=$ALT ;;
  *)     [[ "$1" =~ ^[0-9]+$ ]] || { echo "Unbekannt: $1 (plus, minus, auto, liste oder eine Zahl)"; exit 1; }; NEU=$1 ;;
esac
[ -n "$MIN" ] && [ "$NEU" -lt "$MIN" ] && NEU=$MIN
[ -n "$MAX" ] && [ "$NEU" -gt "$MAX" ] && NEU=$MAX
setze "$AUTO_BEL" 1                                 # 1 = manuell
setze "$BEL" "$NEU"
echo "$NEU" > "$STAND"
