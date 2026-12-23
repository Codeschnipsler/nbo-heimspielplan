#!/usr/bin/env python3
"""
scorepad-empfaenger.py - empfängt die Basketball-Daten des Bodet Scorepad und stellt
sie als JSON für das Overlay bereit.

Der Scorepad (Haupt-Bedienpult) baut selbst eine TCP-Verbindung zu diesem Rechner auf
(Technikermenü > Communication protocols: IP-Adresse des Pi, Port 4001). Dieses Programm
nimmt die Telegramme an, prüft sie (LRC) und wertet sie aus.

    http://<pi>:8090/status.json   aktueller Spielstand (für overlay-roi-2.html)
    http://<pi>:8090/              Kontrollseite (z. B. vom Handy aus)

Aufruf:
    python3 scorepad-empfaenger.py [--port 4001] [--http 8090] [--mitschnitt datei.bin] [--protokoll ordner]

--protokoll schreibt pro Tag zwei Dateien in den Ordner:
    scorepad-JJJJ-MM-TT.log   lesbar: jedes Telegramm mit Uhrzeit, Nummer, Statusbits und Inhalt
                              (nur wenn sich ein Telegramm gegenüber seinem letzten Stand ändert;
                              unbekannte Nummern sind mit "NEU" markiert), dazu Verbindungen
    scorepad-JJJJ-MM-TT.bin   alle Rohdaten, zum Nachspielen mit scorepad-test.py --datei
    liga-JJJJ-MM-TT.jsonl     der Datenstrom der Liga-Grafikseite (live.dbbl-data.de), eine JSON-Zeile
                              pro Änderung (siehe --liga). Zum Auswerten, welche Werte die Liga liefert.

--liga TOKEN | auto | aus   Token der Liga-Grafikseite. "auto" (Standard): aus /home/nbo/liga-token,
                            sonst aus der url in /home/nbo/overlay-roi.html. Nur mit --protokoll.

Nur Python-Standardbibliothek. Protokoll: Bodet 608264A "Network output and protocols",
Kapitel 5 (Basketball).
"""
import argparse
import os
import json
import re
import urllib.parse
import urllib.request
import socket
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SOH, STX, ETX = 0x01, 0x02, 0x03
MAX_PUFFER = 4096

# ---------------------------------------------------------------------------
# Spielstand
# ---------------------------------------------------------------------------
lock = threading.Lock()
status = {
    "zeit": "",                 # "8:23" oder in der letzten Minute "36.9"
    "uhr_laeuft": False,
    "hupe": False,
    "periode": "",              # "1".."4", "OT" = Verlängerung
    "punkte": {"heim": 0, "gast": 0},
    "fouls": {"heim": 0, "gast": 0},          # Teamfouls
    "auszeiten": {"heim": 0, "gast": 0},
    "auszeit_rest": "",         # Countdown einer laufenden Auszeit, z. B. "28"
    "wurfuhr": "",              # "24", "4.3"; "" = dunkel
    "wurfuhr_laeuft": False,
    "wurfuhr_hupe": False,
    "namen": {"heim": "", "gast": ""},
    "letztes_foul": None,       # {"team": "heim", "nummer": "10", "fouls": 3}
    "neues_spiel": False,
    # Spielphase aus Telegramm 18 (Statusbit 0 = Pausen-Countdown, siehe Mitschnitt vom 19.12.2026):
    #   "vor_spiel"  Countdown bis zum Anpfiff (noch keine Periode)
    #   "pause"      kurze Pause zwischen den Perioden (am Pult 2:00)
    #   "halbzeit"   lange Pause (Countdown startet bei 5 Minuten oder mehr, am Pult 15:00)
    #   "spiel"      Spielzeit
    #   "ende"       ab Periode 4 bei 0,0, Punkte ungleich, und 5 s lang keine Pause (siehe ENDE_NACH_S)
    "phase": "",
    "pause": False,
    "uhrzeit": "",              # Uhrzeit des Pultes aus Telegramm 20, z. B. "19:30"
    "auszeit_laeuft": False,    # wird bei status.json aus dem letzten Telegramm 19 berechnet
    "auszeit_team": "",         # "heim"/"gast": wer die laufende Auszeit genommen hat ("" = noch unklar)
}
_pause_start = {"min": 0}
# Spielende: Am Ende JEDER Periode steht die Uhr auf 0,0 mit Hupe. Nach einer Periode, auf die noch eine
# folgt, startet das Pult etwa 2 s später den Pausen-Countdown (Mitschnitt 19.12.: 19:49:43 -> 19:49:45).
# Nach dem Spiel kommt nichts mehr. Deshalb gilt erst als Ende, was 5 s lang so bleibt (U12: kein END
# nach dem 4. Achtel, weil dort die Pause beginnt).
ENDE_NACH_S = 5
_ende = {"seit": 0.0}
# Telegramm 19: msg[3] = Auszeiten Heim, msg[4] = Auszeiten Gast. Die Ziffer der Mannschaft, die die
# Auszeit nimmt, blinkt (alter/neuer Stand im Wechsel). Daran erkennen wir das Team.
_auszeit = {"zeit": 0.0, "heim": set(), "gast": set()}
BEKANNT = {"18": "Zeit/Periode", "36": "Zehntel", "50": "Wurfuhr", "30": "Punkte", "31": "Fouls",
           "19": "Auszeit", "98": "Name Heim", "99": "Name Gast", "20": "Uhrzeit",
           "37": "Nummern Heim", "38": "Nummern Gast", "33": "Spielerfouls H", "34": "Spielerfouls G",
           "32": "Spieler", "56": "Spieler", "60": "?"}


class Protokoll:
    """Schreibt alles, was der Scorepad sendet, mit Uhrzeit mit (lesbar + roh), eine Datei pro Tag."""

    def __init__(self, ordner):
        self.ordner = ordner
        self.letzte = {}                     # Telegrammnummer -> letzter Inhalt (nur Änderungen schreiben)
        self.plock = threading.Lock()
        os.makedirs(ordner, exist_ok=True)

    def _datei(self, endung):
        return os.path.join(self.ordner, time.strftime("scorepad-%Y-%m-%d") + endung)

    def zeile(self, text):
        t = time.time()
        stempel = time.strftime("%H:%M:%S", time.localtime(t)) + ".%03d" % int(t % 1 * 1000)
        with self.plock, open(self._datei(".log"), "a", encoding="utf-8") as f:
            f.write(stempel + "  " + text + "\n")

    def roh(self, data):
        with self.plock, open(self._datei(".bin"), "ab") as f:
            f.write(data)

    def telegramm(self, frame, ok):
        msg = frame[4:-2]
        if not ok:
            self.zeile("FEHLER   " + frame.hex(" "))
            return
        nr = text(msg[:2]) if len(msg) >= 2 else "??"
        if self.letzte.get(nr) == msg:
            return
        self.letzte[nr] = msg
        name = BEKANNT.get(nr, "NEU")
        if nr in ("98", "99"):                # Namen: kein Statusbyte, alles ist Text
            st, rest = "--------", msg[2:]
        else:
            st, rest = format(msg[2] if len(msg) > 2 else 0, "08b"), msg[3:]
        inhalt = "".join(chr(b) if 0x20 <= b < 0x7f else "\\x%02x" % b for b in rest)
        self.zeile("%-2s %-12s status %s  |%s|  %s" % (nr, name, st, inhalt, msg.hex(" ")))


# ---------------------------------------------------------------------------
# Liga-Datenstrom mitschreiben (live.dbbl-data.de/stage.php, wie ihn die Grafikseite der Liga abfragt):
#   ?json=1  schneller Poll (Scoreboard, Uhr, welche Grafik läuft)   - hier jede Sekunde
#   ?data=1  alle Felder der Grafiken (Teamstatistik, Spielerin, ...) - hier alle 3 Sekunden
# Geschrieben wird nur, was sich geändert hat. Ohne gewähltes Spiel wird nur alle 15 s gefragt.
# ---------------------------------------------------------------------------
LIGA_URL = "https://live.dbbl-data.de/stage.php"
LIGA_FLUECHTIG = ("now", "now_ms")       # ändern sich bei jeder Antwort: für den Vergleich weglassen
liga_info = {"an": False, "ok": False, "spiel": False, "zeilen": 0, "fehler": "", "letztes": 0.0}


def liga_token(wert):
    if wert and wert not in ("auto", "aus"):
        return wert
    try:
        with open("/home/nbo/liga-token", encoding="utf-8") as f:
            t = f.read().strip()
            if t:
                return t
    except OSError:
        pass
    try:
        with open("/home/nbo/overlay-roi.html", encoding="utf-8") as f:
            m = re.search(r"live\.dbbl-data\.de/stage\.php\?token=([0-9a-fA-F]+)", f.read())
            return m.group(1) if m else ""
    except OSError:
        return ""


def liga_schleife(token, ordner):
    liga_info["an"] = True
    letzte = {}
    naechste = {"json": 0.0, "data": 0.0}
    while True:
        jetzt = time.time()
        for art, takt in (("json", 1), ("data", 3)):
            if jetzt < naechste[art]:
                continue
            try:
                url = "%s?%s=1&token=%s&_=%d" % (LIGA_URL, art, token, int(jetzt * 1000))
                with urllib.request.urlopen(url, timeout=5) as r:
                    d = json.loads(r.read().decode("utf-8"))
                liga_info["ok"], liga_info["fehler"], liga_info["letztes"] = True, "", time.time()
                if art == "data":
                    liga_info["spiel"] = d.get("ok") is not False
                vergleich = json.dumps({k: v for k, v in d.items() if k not in LIGA_FLUECHTIG}, sort_keys=True, ensure_ascii=False)
                if letzte.get(art) != vergleich:
                    letzte[art] = vergleich
                    t = time.time()
                    zeile = json.dumps({"zeit": time.strftime("%H:%M:%S", time.localtime(t)) + ".%03d" % int(t % 1 * 1000),
                                        "art": art, "daten": d}, ensure_ascii=False)
                    with open(os.path.join(ordner, time.strftime("liga-%Y-%m-%d.jsonl")), "a", encoding="utf-8") as f:
                        f.write(zeile + "\n")
                    liga_info["zeilen"] += 1
            except Exception as e:           # Netz weg, Server aus: weiter versuchen, der Empfang läuft davon unberührt
                liga_info["ok"], liga_info["fehler"] = False, str(e)[:120]
            naechste[art] = time.time() + (takt if liga_info["spiel"] else 15)
        time.sleep(0.2)


protokoll = None
info = {"verbunden": False, "gegenstelle": "", "telegramme": 0, "fehler": 0, "letztes": 0.0, "start": time.time(),
        "bytes": 0, "verbindungen": 0, "rohdaten": ""}


def lrc(frame):
    """LRC laut Bodet: XOR der Bytes nach SOH bis einschließlich ETX, & 0x7F, < 32 -> + 32."""
    x = 0
    for b in frame:
        x ^= b
    x &= 0x7F
    return x + 0x20 if x < 0x20 else x


def zeichen(b):
    # ASCII und Latin-1 (Umlaute: das Pult sendet z. B. EIMSB\xdcTTEL)
    return chr(b) if 0x20 <= b < 0x7F or 0xA0 <= b <= 0xFF else " "


def text(bs):
    return "".join(zeichen(b) for b in bs)


def zahl(bs):
    t = text(bs).strip()
    return int(t) if t.isdigit() else 0


def auswerten(msg):
    """msg = Bytes zwischen CTRL und ETX, beginnend mit der zweistelligen Telegrammnummer."""
    if len(msg) < 2:
        return False
    nr = text(msg[:2])
    s = status
    if nr == "18" and len(msg) >= 13:              # Spielzeit, Auszeiten, Periode
        st = msg[2]
        s["uhr_laeuft"] = not (st & 0x02)
        s["hupe"] = bool(st & 0x04)
        s["neues_spiel"] = bool(st & 0x40)
        if zeichen(msg[6]) == "D":                   # letzte Minute: SS D t
            s["zeit"] = "%d.%s" % (zahl(msg[4:6]), text(msg[7:8]).strip() or "0")
        else:
            s["zeit"] = "%d:%02d" % (zahl(msg[4:6]), zahl(msg[6:8]))
        s["auszeiten"]["heim"] = zahl(msg[8:9])
        s["auszeiten"]["gast"] = zahl(msg[9:10])
        p = text(msg[12:13]).strip()
        s["periode"] = "OT" if p == "E" else p
        pause = bool(st & 0x01)
        if pause and not s["pause"]:
            _pause_start["min"] = zahl(msg[4:6]) if zeichen(msg[6]) != "D" else 0
        s["pause"] = pause
        if pause:
            _ende["seit"] = 0.0
            s["phase"] = "vor_spiel" if not s["periode"] else ("halbzeit" if _pause_start["min"] >= 5 else "pause")
        else:
            abgelaufen = s["zeit"] in ("0.0", "0:00") and not s["uhr_laeuft"]
            spaet = s["periode"] == "OT" or (s["periode"].isdigit() and int(s["periode"]) >= 4)
            kandidat = abgelaufen and spaet and s["punkte"]["heim"] != s["punkte"]["gast"]
            if not kandidat:
                _ende["seit"] = 0.0
            elif not _ende["seit"]:
                _ende["seit"] = time.time()
            s["phase"] = "spiel"           # "ende" setzt phase_jetzt() nach ENDE_NACH_S
        return True
    if nr == "20" and len(msg) >= 6:               # Uhrzeit des Pultes: HHMM (ab dem Statusbyte)
        hm = text(msg[2:6])
        if hm.strip().isdigit():
            s["uhrzeit"] = "%d:%s" % (zahl(msg[2:4]), hm[2:4])
        return True
    if nr == "36" and len(msg) >= 5:               # Zehntel in der letzten Minute
        s["zeit"] = "%d.%s" % (zahl(msg[2:4]), text(msg[4:5]).strip() or "0")
        return True
    if nr == "50" and len(msg) >= 5:               # Wurfuhr
        st = msg[2]
        s["wurfuhr_laeuft"] = not (st & 0x02)
        s["wurfuhr_hupe"] = bool(st & 0x04)
        if st & 0x08:                                # dunkel geschaltet
            s["wurfuhr"] = ""
        elif st & 0x10:                              # Sekunden und Zehntel
            s["wurfuhr"] = "%d.%s" % (zahl(msg[3:4]), text(msg[4:5]).strip() or "0")
        else:
            s["wurfuhr"] = str(zahl(msg[3:5]))
        return True
    if nr == "30" and len(msg) >= 9:               # Punkte
        s["punkte"]["heim"] = zahl(msg[3:6])
        s["punkte"]["gast"] = zahl(msg[6:9])
        return True
    if nr == "31" and len(msg) >= 7:               # Teamfouls (+ letztes Einzelfoul)
        s["fouls"]["heim"] = zahl(msg[4:5])
        s["fouls"]["gast"] = zahl(msg[6:7])
        # Letztes Foul: Das Pult zeigt es etwa 6 s lang (Nummer, Fouls des Spielers, Team 1/2), dann ist das
        # Feld wieder leer. Solange es dasteht, blendet das Overlay den Foul-Balken ein.
        if len(msg) >= 11 and text(msg[7:9]).strip():
            team = {"1": "heim", "2": "gast"}.get(text(msg[10:11]))
            s["letztes_foul"] = {"team": team, "nummer": text(msg[7:9]).strip(), "fouls": zahl(msg[9:10])}
        else:
            s["letztes_foul"] = None
        return True
    if nr == "19" and len(msg) >= 7:               # Auszeit-Countdown
        s["auszeit_rest"] = text(msg[5:7]).strip()
        jetzt = time.time()
        if jetzt - _auszeit["zeit"] > 3:              # neue Auszeit
            _auszeit["heim"], _auszeit["gast"] = set(), set()
            s["auszeit_team"] = ""
        _auszeit["zeit"] = jetzt
        _auszeit["heim"].add(msg[3])
        _auszeit["gast"].add(msg[4])
        h, g = len(_auszeit["heim"]) > 1, len(_auszeit["gast"]) > 1
        if h != g:
            s["auszeit_team"] = "heim" if h else "gast"
        return True
    if nr in ("98", "99") and len(msg) >= 3:       # Mannschaftsnamen
        s["namen"]["heim" if nr == "98" else "gast"] = text(msg[2:20]).strip()
        return True
    return False                                     # andere Telegramme: ignorieren


class Zerleger:
    """Setzt Telegramme aus dem TCP-Strom zusammen (auch wenn sie auf mehrere Pakete verteilt sind)."""

    def __init__(self, mitschnitt=None):
        self.puffer = bytearray()
        self.mitschnitt = mitschnitt

    def daten(self, data):
        # Rohdaten mitzählen und (für die Fehlersuche) mitschneiden, auch wenn sie nicht ins Format passen
        with lock:
            info["bytes"] += len(data)
            info["rohdaten"] = (info["rohdaten"] + " " + data[-48:].hex(" ")).strip()[-200:]
        if self.mitschnitt:
            with open(self.mitschnitt, "ab") as f:
                f.write(data)
        if protokoll:
            protokoll.roh(data)
        self.puffer += data
        ergebnisse = []
        while True:
            a = self.puffer.find(SOH)
            if a < 0:
                self.puffer.clear()
                break
            if a > 0:
                del self.puffer[:a]
            e = self.puffer.find(ETX, 1)
            if e < 0 or e + 1 >= len(self.puffer):   # unvollständig: auf mehr Daten warten
                if len(self.puffer) > MAX_PUFFER:
                    self.puffer.clear()
                break
            frame = bytes(self.puffer[:e + 2])
            del self.puffer[:e + 2]
            ergebnisse.append(self.telegramm(frame))
        return ergebnisse

    def telegramm(self, frame):
        # frame = SOH Adresse STX CTRL Nachricht ETX LRC
        # Prüfsumme laut Handbuch über Adresse bis ETX. Die Beispiele zur Wurfuhr (Telegramm 50) im
        # Handbuch sind aber ohne ETX gerechnet - deshalb gilt auch diese Variante.
        ok = len(frame) >= 6 and frame[2] == STX and frame[-1] in (lrc(frame[1:-1]), lrc(frame[1:-2]))
        if protokoll:
            try:
                protokoll.telegramm(frame, ok)
            except Exception as e:           # Mitschreiben darf den Empfang nie stören
                print("Protokoll:", e, flush=True)
        with lock:
            if not ok:
                info["fehler"] += 1
                return False
            info["telegramme"] += 1
            info["letztes"] = time.time()
            auswerten(frame[4:-2])
        return True


# ---------------------------------------------------------------------------
# TCP: der Scorepad verbindet sich hierher
# ---------------------------------------------------------------------------
def verbindung(conn, addr, mitschnitt):
    z = Zerleger(mitschnitt)
    conn.settimeout(120)                     # ohne Daten 2 Minuten -> Verbindung gilt als tot
    with lock:
        info["verbunden"] = True
        info["gegenstelle"] = addr[0]
        info["verbindungen"] += 1
    print("Scorepad verbunden:", addr[0], flush=True)
    if protokoll:
        protokoll.zeile("--- verbunden mit " + addr[0])
    try:
        while True:
            data = conn.recv(1024)
            if not data:
                break
            z.daten(data)
    except OSError as e:
        print("Verbindung beendet:", e, flush=True)
    finally:
        conn.close()
        with lock:
            info["verbunden"] = False
        print("Scorepad getrennt:", addr[0], flush=True)
        if protokoll:
            protokoll.zeile("--- getrennt")


def tcp_server(port, mitschnitt):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", port))
    srv.listen(4)
    print("Warte auf den Scorepad an Port", port, flush=True)
    while True:
        conn, addr = srv.accept()
        conn.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        threading.Thread(target=verbindung, args=(conn, addr, mitschnitt), daemon=True).start()


# ---------------------------------------------------------------------------
# HTTP: JSON für das Overlay und eine Kontrollseite
# ---------------------------------------------------------------------------
KONTROLLE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Scorepad</title><body style="font:16px Arial;margin:16px;background:#111;color:#eee">
<h2 style="margin:0 0 8px">Scorepad-Empfänger</h2><div id="k" style="font-size:22px;margin:8px 0"></div>
<pre id="j" style="background:#222;padding:8px"></pre><script>
async function f(){try{const s=await (await fetch('status.json',{cache:'no-store'})).json();
document.getElementById('k').innerHTML=(s.verbunden?'<b style="color:#5f5">verbunden</b> mit '+s.gegenstelle:'<b style="color:#f55">nicht verbunden</b>')+
' &middot; letztes Telegramm vor '+(s.alter_s===null?'-':s.alter_s+' s')+' &middot; '+s.verbindungen+' Verbindungen, '+s.bytes+' Bytes empfangen<br>'+s.punkte.heim+' : '+s.punkte.gast+' &middot; '+s.zeit+' &middot; Periode '+s.periode+' &middot; Phase '+(s.phase||'-')+(s.auszeit_laeuft?' &middot; AUSZEIT '+(s.auszeit_team||'')+' '+s.auszeit_rest:'')+' &middot; Wurfuhr '+(s.wurfuhr||'-')+
'<br>Liga-Daten: '+(!s.liga||!s.liga.an?'aus':(s.liga.ok?'<b style="color:#5f5">erreichbar</b>':'<b style="color:#f55">nicht erreichbar</b> '+s.liga.fehler)+(s.liga.ok?(s.liga.spiel?' &middot; Spiel gewählt':' &middot; kein Spiel gewählt'):'')+' &middot; '+s.liga.zeilen+' Zeilen mitgeschrieben')+
'<br>YouTube-Kanal: '+(s.spiel&&s.spiel.d1!==null?(s.spiel.d1?'D1-Spiel':'anderes Spiel')+' ('+s.spiel.team+')':'noch keine Meldung vom Overlay')+(s.kanal&&s.kanal.gesetzt?' &middot; '+(s.kanal.gesetzt==='kanal-d1'?'DBB-Kanal':'Harrys Kanal'):'')+(s.kanal&&s.kanal.meldung?' &middot; '+s.kanal.meldung:'');
document.getElementById('j').textContent=JSON.stringify(s,null,2);}catch(e){document.getElementById('k').textContent='Fehler: '+e;}}
f();setInterval(f,500);</script>"""


def auszeit_jetzt():
    """Auszeit läuft: Countdown (Telegramm 19) kam in den letzten 2 s und ist nicht bei 0."""
    return time.time() - _auszeit["zeit"] < 2 and zahl(status["auszeit_rest"].encode()) > 0


# ---------------------------------------------------------------------------
# Aktion bei Phasenwechsel (z. B. Hallenmikro): --aktion /home/nbo/taste.sh
# Ruft "<aktion> mikro-aus" in PREGAME, TIMEOUT, PAUSE, HALFTIME und END, "<aktion> mikro-an" im Spiel.
# Nur bei einem Wechsel, nie wiederholt. Liegt die Datei AUTOMATIK_AUS, passiert nichts.
# ---------------------------------------------------------------------------
AUTOMATIK_AUS = "/home/nbo/.mikro-automatik-aus"
STILLE_PHASEN = ("vor_spiel", "timeout", "pause", "halbzeit", "ende")


def aktion_schleife(aktion):
    letzte = None
    while True:
        time.sleep(0.5)
        with lock:
            phase = "timeout" if auszeit_jetzt() else phase_jetzt()
            verbunden = info["verbunden"] or (info["letztes"] and time.time() - info["letztes"] < 10)
        if not phase or not verbunden:
            continue
        soll = "mikro-aus" if phase in STILLE_PHASEN else "mikro-an"
        if soll == letzte:
            continue
        letzte = soll
        if os.path.exists(AUTOMATIK_AUS):
            print("Phase %s: Automatik aus, nichts geschaltet" % phase, flush=True)
            continue
        print("Phase %s: %s %s" % (phase, aktion, soll), flush=True)
        if protokoll:
            protokoll.zeile("--- Phase %s: %s" % (phase, soll))
        try:
            subprocess.run([aktion, soll], timeout=15)
        except Exception as e:
            print("Aktion fehlgeschlagen:", e, flush=True)


# ---------------------------------------------------------------------------
# YouTube-Kanal automatisch: Das Overlay meldet jede paar Sekunden sein gewähltes Spiel (/spiel?d1=1&team=..).
# Ändert sich, ob es ein D1-Spiel ist, ruft der Empfänger "<aktion> kanal-d1" bzw. "<aktion> kanal-harry"
# (taste.sh drückt dann die Companion-Taste, aber nur ohne laufenden Stream). Klappt es nicht (Stream läuft,
# Companion nicht erreichbar), wird es alle 30 s wieder versucht. Von Hand umschalten geht jederzeit über die
# Tasten; die Automatik drückt erst wieder, wenn das Overlay ein Spiel der anderen Art wählt.
# Liegt die Datei KANAL_AUS, passiert nichts.
# ---------------------------------------------------------------------------
KANAL_AUS = "/home/nbo/.kanal-automatik-aus"
spiel = {"d1": None, "team": "", "gegner": "", "zeit": 0.0}
kanal_info = {"gesetzt": "", "meldung": ""}


def kanal_schleife(aktion):
    naechster_versuch = 0.0
    while True:
        time.sleep(1)
        with lock:
            d1, gemeldet = spiel["d1"], spiel["zeit"]
        if d1 is None or not gemeldet:
            continue
        soll = "kanal-d1" if d1 else "kanal-harry"
        if soll == kanal_info["gesetzt"] or time.time() < naechster_versuch:
            continue
        if os.path.exists(KANAL_AUS):
            kanal_info["meldung"] = "Automatik aus"
            naechster_versuch = time.time() + 30
            continue
        try:
            r = subprocess.run([aktion, soll], timeout=20, capture_output=True, text=True)
            ok = r.returncode == 0
            fehler = (r.stderr or r.stdout or "").strip()[:160]
        except Exception as e:
            ok, fehler = False, str(e)[:160]
        if ok:
            kanal_info["gesetzt"], kanal_info["meldung"] = soll, "umgeschaltet " + time.strftime("%H:%M:%S")
            print("Kanal: %s (Spiel %s)" % (soll, spiel["team"]), flush=True)
            if protokoll:
                protokoll.zeile("--- Kanal: %s (Spiel %s vs %s)" % (soll, spiel["team"], spiel["gegner"]))
        else:
            kanal_info["meldung"] = "nicht umgeschaltet: " + fehler
            naechster_versuch = time.time() + 30
            print("Kanal %s nicht umgeschaltet: %s" % (soll, fehler), flush=True)


def phase_jetzt():
    """Phase für status.json; das Pult sendet nach dem Spiel nichts mehr, deshalb hier mit der Uhr prüfen."""
    if status["phase"] == "spiel" and _ende["seit"] and time.time() - _ende["seit"] >= ENDE_NACH_S:
        return "ende"
    return status["phase"]


class Http(BaseHTTPRequestHandler):
    def do_GET(self):
        pfad = self.path.split("?")[0]
        if pfad == "/spiel":                          # Meldung des Overlays: welches Spiel ist gewählt?
            q = urllib.parse.parse_qs(self.path.partition("?")[2])
            with lock:
                spiel["d1"] = q.get("d1", [""])[0] == "1"
                spiel["team"] = q.get("team", [""])[0][:60]
                spiel["gegner"] = q.get("gegner", [""])[0][:80]
                spiel["zeit"] = time.time()
            body = b"ok"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if pfad == "/status.json":
            with lock:
                d = json.loads(json.dumps(status))
                d["verbunden"] = info["verbunden"]
                d["gegenstelle"] = info["gegenstelle"]
                d["telegramme"] = info["telegramme"]
                d["fehler"] = info["fehler"]
                d["bytes"] = info["bytes"]
                d["verbindungen"] = info["verbindungen"]
                d["rohdaten"] = info["rohdaten"]
                d["phase"] = phase_jetzt()
                d["alter_s"] = round(time.time() - info["letztes"], 1) if info["letztes"] else None
                # Auszeit läuft: Countdown (Telegramm 19) kam in den letzten 2 s und ist nicht bei 0
                d["auszeit_laeuft"] = auszeit_jetzt()
                d["liga"] = dict(liga_info)
                d["spiel"] = dict(spiel)
                d["kanal"] = dict(kanal_info)
            body, typ = json.dumps(d, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8"
        elif pfad == "/":
            body, typ = KONTROLLE.encode("utf-8"), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", typ)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")   # Overlay läuft als Datei (file://)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def main():
    ap = argparse.ArgumentParser(description="Bodet Scorepad (Basketball) -> JSON")
    ap.add_argument("--port", type=int, default=4001, help="TCP-Port, auf den sich der Scorepad verbindet (Standard 4001)")
    ap.add_argument("--http", type=int, default=8090, help="Port für status.json (Standard 8090)")
    ap.add_argument("--mitschnitt", default="", help="alle empfangenen Daten roh in diese Datei anhängen (zum Nachspielen)")
    ap.add_argument("--protokoll", default="", help="Ordner: alles mit Uhrzeit mitschreiben, eine lesbare und eine Roh-Datei pro Tag")
    ap.add_argument("--liga", default="auto", help="Token der Liga-Grafikseite zum Mitschreiben ihres Datenstroms (auto/aus/TOKEN, nur mit --protokoll)")
    ap.add_argument("--aktion", default="", help="Programm, das bei Phasenwechsel mit mikro-aus / mikro-an aufgerufen wird (z. B. /home/nbo/taste.sh)")
    a = ap.parse_args()
    global protokoll
    if a.protokoll:
        protokoll = Protokoll(a.protokoll)
        print("Protokoll in", a.protokoll, flush=True)
    if a.protokoll and a.liga != "aus":
        token = liga_token(a.liga)
        if token:
            threading.Thread(target=liga_schleife, args=(token, a.protokoll), daemon=True).start()
            print("Liga-Datenstrom wird mitgeschrieben", flush=True)
        else:
            print("Liga-Datenstrom: kein Token gefunden (/home/nbo/liga-token oder overlay-roi.html)", flush=True)
    threading.Thread(target=tcp_server, args=(a.port, a.mitschnitt or None), daemon=True).start()
    if a.aktion:
        threading.Thread(target=aktion_schleife, args=(a.aktion,), daemon=True).start()
        threading.Thread(target=kanal_schleife, args=(a.aktion,), daemon=True).start()
        print("Aktion bei Phasenwechsel:", a.aktion, flush=True)
    print("Status unter http://<diese-adresse>:%d/" % a.http, flush=True)
    ThreadingHTTPServer(("0.0.0.0", a.http), Http).serve_forever()


if __name__ == "__main__":
    main()
