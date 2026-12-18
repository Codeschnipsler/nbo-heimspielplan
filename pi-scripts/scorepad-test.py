#!/usr/bin/env python3
"""
scorepad-test.py - spielt einen Bodet Scorepad nach (Basketball), zum Testen von
scorepad-empfaenger.py und dem Overlay ohne echtes Pult.

    python3 scorepad-test.py                     simuliertes Spiel an localhost:4001
    python3 scorepad-test.py --ziel 192.168.1.20 an einen anderen Rechner
    python3 scorepad-test.py --datei mitschnitt.bin   einen Mitschnitt nachspielen
    python3 scorepad-test.py --handbuch          nur die Beispieltelegramme aus dem Bodet-Handbuch

Nur Python-Standardbibliothek.
"""
import argparse
import socket
import time

SOH, STX, ETX = 0x01, 0x02, 0x03


def lrc(frame):
    x = 0
    for b in frame:
        x ^= b
    x &= 0x7F
    return x + 0x20 if x < 0x20 else x


def telegramm(msg):
    """msg = Nachricht ab Telegrammnummer, als bytes. Ergibt den kompletten Rahmen."""
    inner = bytes([0x7F, STX, 0x47]) + msg + bytes([ETX])
    return bytes([SOH]) + inner + bytes([lrc(inner)])


def b(s):
    return s.encode("latin-1")


# Beispieltelegramme aus dem Handbuch 608264A (Kapitel 5), unverändert
HANDBUCH = """
01 7F 02 47 31 38 80 35 20 31 35 36 30 30 20 20 31 20 03 26
01 7F 02 47 35 30 80 32 34 03 39
01 7F 02 47 31 38 80 35 20 31 35 35 30 30 20 20 31 20 03 25
01 7F 02 47 35 30 80 32 33 03 3E
01 7F 02 47 31 38 80 35 33 36 44 39 30 30 20 20 31 20 03 6C
01 7F 02 47 33 36 33 36 39 03 20
01 7F 02 47 33 36 33 36 38 03 21
01 7F 02 47 31 38 82 35 33 35 44 38 30 30 20 20 31 20 03 6C
01 7F 02 47 35 30 86 20 30 03 29
01 7F 02 47 35 30 82 20 30 03 2D
"""


def handbuch_frames():
    return [bytes(int(x, 16) for x in z.split()) for z in HANDBUCH.strip().splitlines()]


def spiel():
    """Ein kurzes simuliertes Spiel: Uhr läuft, Wurfuhr, Punkte, Fouls, letzte Minute."""
    heim, gast, fh, fg = 45, 38, 2, 3
    yield telegramm(b("98") + b("NBO OBERHAUSEN".ljust(18)))
    yield telegramm(b("99") + b("GAESTE".ljust(18)))
    sek = 2 * 60 + 5            # 2:05 im 4. Viertel
    wurf = 24
    while sek >= 0:
        letzte_minute = sek < 60
        st = 0x80
        if letzte_minute:
            zeit = b("%2d" % sek) + b("D") + b("0")
        else:
            zeit = b("%2d%02d" % (sek // 60, sek % 60))
        yield telegramm(b("18") + bytes([st]) + b("5") + zeit + b("12") + b("  ") + b("4") + b(" "))
        if letzte_minute:
            for t in range(9, -1, -1):
                yield telegramm(b("36") + b("%2d" % sek) + b(str(t)))
        # Wurfuhr: unter 5 s in Zehnteln
        if wurf < 5:
            yield telegramm(b("50") + bytes([0x90]) + b(str(wurf)) + b("0"))
        else:
            yield telegramm(b("50") + bytes([0x80]) + b("%2d" % wurf))
        if sek % 11 == 0:
            heim += 2
            wurf = 24
        elif sek % 17 == 0:
            gast += 3
            wurf = 24
        else:
            wurf = 24 if wurf == 0 else wurf - 1
        if sek % 23 == 0:
            fh = min(5, fh + 1)
            yield telegramm(b("31") + b("5") + b(" ") + b(str(fh)) + b(" ") + b(str(fg)) + b("10") + b("3") + b("1"))
        yield telegramm(b("30") + b("5") + b("%3d" % heim) + b("%3d" % gast))
        sek -= 1
    # Spielende: Uhr aus, Hupe
    yield telegramm(b("18") + bytes([0x86]) + b("5") + b(" 0D0") + b("12") + b("  ") + b("4") + b(" "))


def main():
    ap = argparse.ArgumentParser(description="Bodet Scorepad nachspielen")
    ap.add_argument("--ziel", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=4001)
    ap.add_argument("--datei", default="", help="Mitschnitt (von scorepad-empfaenger.py --mitschnitt) nachspielen")
    ap.add_argument("--handbuch", action="store_true", help="nur die Beispieltelegramme aus dem Handbuch senden")
    ap.add_argument("--takt", type=float, default=1.0, help="Sekunden pro Spielsekunde (kleiner = schneller)")
    a = ap.parse_args()

    s = socket.create_connection((a.ziel, a.port), timeout=5)
    print("Verbunden mit %s:%d" % (a.ziel, a.port))
    if a.datei:
        data = open(a.datei, "rb").read()
        frames, i = [], 0
        while True:
            x = data.find(bytes([SOH]), i)
            e = data.find(bytes([ETX]), x + 1) if x >= 0 else -1
            if x < 0 or e < 0 or e + 1 >= len(data):
                break
            frames.append(data[x:e + 2]); i = e + 2
        for f in frames:
            s.sendall(f); time.sleep(0.05 * a.takt)
    elif a.handbuch:
        for f in handbuch_frames():
            s.sendall(f); time.sleep(0.2 * a.takt)
    else:
        for f in spiel():
            s.sendall(f)
            n = f[4:6]
            time.sleep((0.1 if n == b"36" else 0.25 if n == b"18" else 0.02) * a.takt)
    s.close()
    print("Fertig.")


if __name__ == "__main__":
    main()
