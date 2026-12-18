#!/bin/sh
export XDG_RUNTIME_DIR=/run/user/1000
export WAYLAND_DISPLAY=wayland-0
# Kamera-Backup-Seite (overlay-roi-2.html) von GitHub holen; $1 = Sekunden, die auf Netz gewartet wird
kamera_seite_holen() {
  OVERLAY_WARTEN="$1" \
  OVERLAY_URL=https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/overlay-roi-2.html \
  OVERLAY_ZIEL=/home/nbo/overlay-roi-2.html \
  OVERLAY_TITEL="Halle Overlay ROI Kamera" \
  /home/nbo/update-overlay.sh
}
case "$1" in
  overlay)    wtype b ;;
  alles)      wtype -M shift b -m shift ;;
  neu)        wtype a ;;
  weiter)     wtype g ;;
  zurueck)    wtype -M shift g -m shift ;;
  kalib)      wtype d ;;
  saum-minus) wtype '[' ;;
  saum-plus)  wtype ']' ;;
  element)    wtype n ;;
  musik)      wtype m ;;
  wurfuhr)    wtype w;;
  neuladen)   wtype -k F5 ;;
  update)
    # neueste overlay-roi.html und overlay-roi-2.html (Kamera-Backup) von GitHub holen, dann neu laden
    OVERLAY_WARTEN=15 /home/nbo/update-overlay.sh
    kamera_seite_holen 5
    sleep 1
    wtype -k F5 ;;
  umschalten)
    # HDMI-Grabber (overlay-roi.html) <-> USB-Kamera (overlay-roi-2.html); fehlt die Kamera-Seite, erst holen
    [ -f /home/nbo/overlay-roi-2.html ] || kamera_seite_holen 15
    [ -f /home/nbo/overlay-roi-2.html ] || exit 1
    wtype u ;;
  datenquelle) wtype q ;;                                # Kamera-Backup: Zahlen auto / nur Scorepad / nur Kamera
  foto)       wtype f ;;                                  # Kamera-Backup: Kamerabild als PNG in ~/Downloads
  ecken)      wtype s ;;                                  # Kalibrierung: Ziel -> Quelle -> Ecken
  kamera)     /home/nbo/kamera-einstellen.sh ;;           # Kamera fest einstellen (Belichtung, Fokus, 50 Hz)
  heller)     /home/nbo/kamera-einstellen.sh plus ;;
  dunkler)    /home/nbo/kamera-einstellen.sh minus ;;
  sponsor)    wtype x ;;
  quelle)     wtype s ;;
  links)      wtype -k Left ;;
  rechts)     wtype -k Right ;;
  hoch)       wtype -k Up ;;
  runter)     wtype -k Down ;;
  maus)
    # Zeiger einmal hin und zurück bewegen, damit Firefox ihn ausblendet
    # (gehört auf die Stream-Taste in Companion, direkt vor den Stream-Start)
    wlrctl pointer move 1 0
    wlrctl pointer move -1 0 ;;
  breiter)    wtype -M ctrl -k Right -m ctrl ;;
  schmaler)   wtype -M ctrl -k Left -m ctrl ;;
  *) exit 1 ;;
esac
