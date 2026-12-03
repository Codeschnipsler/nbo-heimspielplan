#!/bin/bash
# Lädt Dateien vom Pi nach GitHub in den Ordner pi-scripts/ (ohne git, über die GitHub-API).
#
# Aufruf:   ./github-sichern.sh taste.sh [weitere Dateien …]
#
# Einmalig einrichten: einen Fine-grained Token anlegen (GitHub → Settings → Developer settings →
# Fine-grained tokens → nur Repository nbo-heimspielplan, Berechtigung „Contents: Read and write“)
# und auf dem Pi speichern:
#   nano ~/.github-token        (Token einfügen, speichern)
#   chmod 600 ~/.github-token
# Der Token bleibt nur auf dem Pi und kommt nie ins Repo.

set -u
REPO="${GITHUB_REPO:-Codeschnipsler/nbo-heimspielplan}"
ORDNER="${GITHUB_ORDNER:-pi-scripts}"
BRANCH="${GITHUB_BRANCH:-main}"
TOKEN_DATEI="${GITHUB_TOKEN_DATEI:-$HOME/.github-token}"
PY="$(command -v python3 || command -v python)" || { echo "python3 fehlt."; exit 1; }

[ $# -ge 1 ] || { echo "Aufruf: $0 DATEI [DATEI …]   (lädt nach $REPO/$ORDNER/)"; exit 1; }
[ -r "$TOKEN_DATEI" ] || { echo "Kein Token gefunden: $TOKEN_DATEI (siehe Kopf dieses Skripts)."; exit 1; }
TOKEN="$(tr -d ' \r\n' < "$TOKEN_DATEI")"
fehler=0

for datei in "$@"; do
  [ -f "$datei" ] || { echo "✗ $datei: nicht gefunden"; fehler=1; continue; }
  name="$(basename "$datei")"
  api="https://api.github.com/repos/$REPO/contents/$ORDNER/$name"

  # Schutz: das Repo ist öffentlich – keine Zugangsdaten hochladen
  if grep -q -i -E 'github_pat_|ghp_|passw(or)?d *=|token *=|secret *=|stream.?key' "$datei"; then
    echo "⚠ $name enthält etwas, das nach Zugangsdaten aussieht:"
    grep -n -i -E 'github_pat_|ghp_|passw(or)?d *=|token *=|secret *=|stream.?key' "$datei" | head -5
    read -r -p "  Trotzdem öffentlich hochladen? [j/N] " antwort
    [ "$antwort" = "j" ] || { echo "  übersprungen."; continue; }
  fi

  # Bisherigen Stand auf GitHub holen (sha), um zu ersetzen bzw. unverändert zu überspringen
  alt="$(curl -sS -H "Authorization: Bearer $TOKEN" -H 'Accept: application/vnd.github+json' "$api?ref=$BRANCH")"
  ergebnis="$("$PY" - "$datei" "$name" "$BRANCH" "$(hostname)" "$alt" <<'PY'
import base64, hashlib, json, sys
datei, name, branch, host, alt = sys.argv[1:6]
daten = open(datei, 'rb').read()
try: sha = json.loads(alt).get('sha') or ''
except Exception: sha = ''
eigen = hashlib.sha1(b'blob %d\0' % len(daten) + daten).hexdigest()   # Git-Prüfsumme der lokalen Datei
if sha == eigen: print('GLEICH'); sys.exit()
body = {'message': f'Sicherung vom Pi ({host}): {name}', 'content': base64.b64encode(daten).decode(), 'branch': branch}
if sha: body['sha'] = sha
print(json.dumps(body))
PY
)"
  if [ "$ergebnis" = "GLEICH" ]; then echo "= $name: auf GitHub schon aktuell"; continue; fi

  code="$(printf '%s' "$ergebnis" | curl -sS -o /tmp/github-sichern.$$ -w '%{http_code}' -X PUT \
          -H "Authorization: Bearer $TOKEN" -H 'Accept: application/vnd.github+json' \
          -H 'Content-Type: application/json' --data-binary @- "$api")"
  case "$code" in
    200) echo "✓ $name: auf GitHub ersetzt" ;;
    201) echo "✓ $name: auf GitHub neu angelegt" ;;
    401|403) echo "✗ $name: GitHub lehnt den Token ab (HTTP $code) – Token/Berechtigung prüfen"; fehler=1 ;;
    *) echo "✗ $name: Fehler HTTP $code"; head -c 300 /tmp/github-sichern.$$; echo; fehler=1 ;;
  esac
  rm -f /tmp/github-sichern.$$
done
exit $fehler
