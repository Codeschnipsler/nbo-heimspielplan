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
# Hallenmikro: die Companion-Taste "Hallen Micro" (Seite/Zeile/Spalte) mit zwei Schritten
# (Schritt 1 = ATEM-Makro 2 "HallenMic ein", Schritt 2 = Makro 4 "HallenMic aus").
# Über die HTTP-Schnittstelle von Companion auf diesem Pi wird erst der gewünschte Schritt gesetzt,
# dann gedrückt - so schaltet es sicher in die richtige Richtung, und die Taste bleibt im Takt:
# danach ist der jeweils andere Schritt dran. Automatisch vom Scorepad-Empfänger bei Pausen.
COMPANION="${COMPANION:-http://127.0.0.1:8000}"
MIKRO_TASTE="${MIKRO_TASTE:-1/2/4}"
MIKRO_AN_SCHRITT="${MIKRO_AN_SCHRITT:-1}"
MIKRO_AUS_SCHRITT="${MIKRO_AUS_SCHRITT:-2}"
# YouTube-Kanal: die Companion-Tasten "NBO (Harrys Kanal)" (oben links) und "D1 Liga" (oben Mitte) führen
# die ATEM-Makros "Youtube_Harry" bzw. "Youtube_DBB" aus. Der Scorepad-Empfänger drückt die passende Taste,
# wenn das Overlay ein anderes Spiel wählt - aber nur, wenn Companion meldet, dass KEIN Stream läuft
# (Variable stream_active der ATEM-Verbindung). Kommt keine klare Antwort, wird nicht gedrückt.
KANAL_HARRY_TASTE="${KANAL_HARRY_TASTE:-1/0/0}"
KANAL_D1_TASTE="${KANAL_D1_TASTE:-1/0/2}"
ATEM_VERBINDUNG="${ATEM_VERBINDUNG:-Atem_Pro_Mini}"
kanal() {
  aktiv="$(curl -fsS -m 5 "$COMPANION/api/variable/$ATEM_VERBINDUNG/stream_active/value" 2>/dev/null)"
  if [ "$aktiv" != "false" ]; then
    echo "Stream läuft oder Zustand unbekannt (stream_active='$aktiv')" >&2
    return 2
  fi
  curl -fsS -m 5 -X POST "$COMPANION/api/location/$1/press" >/dev/null
}
mikro() {
  curl -fsS -m 5 -X POST "$COMPANION/api/location/$MIKRO_TASTE/step?step=$1" >/dev/null &&
  curl -fsS -m 5 -X POST "$COMPANION/api/location/$MIKRO_TASTE/press" >/dev/null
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
  datenquelle) wtype q ;;                                # Quelle der Zahlen: Scorepad -> Kamera -> HDMI
  foto)       wtype f ;;                                  # Kamerabild als PNG in ~/Downloads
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
  mikro-aus)  mikro "$MIKRO_AUS_SCHRITT" ;;
  mikro-an)   mikro "$MIKRO_AN_SCHRITT" ;;
  kanal-d1)    kanal "$KANAL_D1_TASTE" ;;
  kanal-harry) kanal "$KANAL_HARRY_TASTE" ;;
  kanal-auto)
    # Automatik bei der YouTube-Kanalwahl aus/an (Datei liest scorepad-empfaenger.py)
    if [ -e /home/nbo/.kanal-automatik-aus ]; then rm -f /home/nbo/.kanal-automatik-aus; echo "Kanal-Automatik an"
    else touch /home/nbo/.kanal-automatik-aus; echo "Kanal-Automatik aus"; fi ;;
  mikro-auto)
    # Automatik beim Hallenmikro aus/an (Datei liest scorepad-empfaenger.py)
    if [ -e /home/nbo/.mikro-automatik-aus ]; then rm -f /home/nbo/.mikro-automatik-aus; echo "Mikro-Automatik an"
    else touch /home/nbo/.mikro-automatik-aus; echo "Mikro-Automatik aus"; fi ;;
  *) exit 1 ;;
esac
