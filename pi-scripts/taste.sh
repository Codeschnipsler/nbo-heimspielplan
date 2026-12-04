#!/bin/sh
export XDG_RUNTIME_DIR=/run/user/1000
export WAYLAND_DISPLAY=wayland-0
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
    # neueste overlay-roi.html von GitHub holen (max. 15 s auf Netz warten), dann neu laden
    OVERLAY_WARTEN=15 /home/nbo/update-overlay.sh
    sleep 1
    wtype -k F5 ;;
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
