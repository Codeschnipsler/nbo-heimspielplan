#!/bin/bash
# Holt beim Start die neueste overlay-roi.html von GitHub und ersetzt die lokale Datei – nur wenn sie neu und heil ist.
# Läuft als Benutzer nbo. Fehler (kein Internet, kaputte Datei) lassen die bisherige Datei unangetastet.

# Raw-Adresse: liefert den Stand direkt aus dem Repo (kein Warten auf GitHub Pages)
URL="${OVERLAY_URL:-https://raw.githubusercontent.com/Codeschnipsler/nbo-heimspielplan/main/overlay-roi.html}"
ZIEL="${OVERLAY_ZIEL:-/home/nbo/overlay-roi.html}"
SICHERUNGEN="${OVERLAY_SICHERUNGEN:-3}"          # so viele ältere Versionen bleiben als overlay-roi.html.bak1 … erhalten
WARTEN="${OVERLAY_WARTEN:-120}"                   # so viele Sekunden auf Internet warten
LOG="${OVERLAY_LOG:-/home/nbo/update-overlay.log}"
NEULADEN="${OVERLAY_NEULADEN:-}"                  # optional: Befehl zum Neuladen der Seite, falls der Browser schon läuft
TITEL="${OVERLAY_TITEL:-Halle Overlay ROI}"       # <title> der Seite; Kamera-Backup: OVERLAY_TITEL="Halle Overlay ROI Kamera"

log() { echo "$(date '+%F %T') $*" | tee -a "$LOG" >&2; }
# Log klein halten
[ -f "$LOG" ] && [ "$(stat -c %s "$LOG" 2>/dev/null || echo 0)" -gt 200000 ] && tail -n 200 "$LOG" > "$LOG.tmp" && mv "$LOG.tmp" "$LOG"

TMP="$(mktemp "${ZIEL}.neu.XXXXXX")" || { log "FEHLER: kann keine temporäre Datei anlegen"; exit 0; }
trap 'rm -f "$TMP"' EXIT

# 1. Auf Internet warten und herunterladen (cache umgehen)
ok=0; waited=0
while [ "$waited" -le "$WARTEN" ]; do
  code=$(curl -sS -L --max-time 20 -H 'Cache-Control: no-cache' -o "$TMP" -w '%{http_code}' "$URL?v=$(date +%s)" 2>/dev/null)
  if [ "$code" = "200" ]; then ok=1; break; fi
  [ "$code" = "404" ] && { log "Datei auf GitHub nicht gefunden (404): $URL"; exit 0; }
  sleep 5; waited=$((waited+5))
done
[ "$ok" = 1 ] || { log "Kein Download möglich (zuletzt HTTP $code) – lokale Version bleibt."; exit 0; }

# 2. Plausibilitätsprüfung: keine Fehlerseite, nicht abgeschnitten
groesse=$(stat -c %s "$TMP")
if [ "$groesse" -lt 20000 ] || ! grep -qF "<title>$TITEL</title>" "$TMP" || ! tail -c 200 "$TMP" | grep -q '</html>'; then
  log "Heruntergeladene Datei sieht nicht richtig aus ($groesse Bytes) – wird verworfen."; exit 0
fi
# Alte Adressen (Daten im Hauptordner statt data/) würden das Overlay ohne Spielplan lassen
if ! grep -q "nbo-heimspielplan/data/heimspiele.json" "$TMP"; then
  log "Heruntergeladene Datei nutzt alte Adressen (nicht data/heimspiele.json) – wird verworfen."; exit 0
fi

# 3. Nur ersetzen, wenn anders
if [ -f "$ZIEL" ] && cmp -s "$TMP" "$ZIEL"; then log "Schon aktuell ($groesse Bytes)."; exit 0; fi

# 4. Sicherungen rotieren, dann atomar ersetzen
if [ -f "$ZIEL" ]; then
  i=$SICHERUNGEN
  while [ "$i" -gt 1 ]; do [ -f "$ZIEL.bak$((i-1))" ] && mv -f "$ZIEL.bak$((i-1))" "$ZIEL.bak$i"; i=$((i-1)); done
  cp -p "$ZIEL" "$ZIEL.bak1"; alt="  Alte Version: $ZIEL.bak1"
fi
chmod 644 "$TMP"; mv -f "$TMP" "$ZIEL"; trap - EXIT
log "Neue Version installiert ($groesse Bytes).${alt:-}"

# 5. Falls der Browser schon läuft: Seite neu laden
[ -n "$NEULADEN" ] && { sleep 2; eval "$NEULADEN" >/dev/null 2>&1 || log "Neuladen nicht möglich – bitte F5."; }
exit 0
