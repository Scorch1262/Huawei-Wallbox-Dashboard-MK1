#!/usr/bin/env python3
"""Testgegenstelle ohne echte Wallbox.

  python wallbox_simulator.py                  Modbus wie hinter EMMA (Port 15021)
  python wallbox_simulator.py --direkt         Modbus-Profil "direkt"
  python wallbox_simulator.py --ocpp ws-Host:8887   spielt eine Wallbox per OCPP
"""

import base64
import json
import os
import random
import socket
import socketserver
import struct
import sys
import threading
import time


def u32(v):
    v &= 0xFFFFFFFF
    return [v >> 16, v & 0xFFFF]


def text(s, words):
    raw = s.encode().ljust(words * 2, b"\0")
    return list(struct.unpack(f">{words}H", raw))


def registers(mode):
    """-> {unit: {adresse: wort}}"""
    jitter = random.uniform(-0.15, 0.15)
    amps = [15.7 + jitter, 15.8 + jitter, 15.6 + jitter]
    volts = [231.4, 230.2, 232.1]
    power = sum(a * v for a, v in zip(amps, volts)) / 1000
    units = {}

    def put(unit, addr, words):
        for i, w in enumerate(words):
            units.setdefault(unit, {})[addr + i] = w

    if mode == "direkt":
        for i in range(3):
            put(1, 4096 + 2 * i, u32(round(volts[i] * 10)))
            put(1, 4102 + 2 * i, u32(round(amps[i] * 10)))
        put(1, 4108, u32(round(power * 10)))
        put(1, 4110, u32(3))
        return units
    st, gun = 6, 7
    for addr, s, n in ((30015, "SIM0000001", 16), (30031, "V100R023C10", 16), (30058, "A", 16),
                       (30078, "SCharger-22KT-S0", 14), (30094, "SIM-WALLBOX", 16)):
        put(st, addr, text(s, n))
    put(st, 30076, u32(110))
    for i in range(3):
        put(st, 30500 + 2 * i, u32(round(volts[i] * 10)))
    total = 1234000 + int((time.time() % 36000) * 3)
    for addr, v in ((30506, total), (30508, 342), (30510, 41), (30512, 110), (30514, -61), (30516, 0), (30518, 1),
                    (40000, 110), (40004, 63), (40032, 1), (40038, 3)):
        put(st, addr, u32(v))
    vals = [(31004, 110), (31006, 3), (31008, 1), (31010, 298)]
    vals += [(31012 + 2 * i, round(volts[i] * 10)) for i in range(3)]
    vals += [(31018 + 2 * i, round(amps[i] * 10)) for i in range(3)]
    vals += [(31024, round(power * 10)), (31026, total), (31028, 27), (31030, 0), (31032, 32), (31034, 1),
             (31036, 0), (31038, 0), (31040, 0), (41000, 0), (41002, 160), (41004, 0), (41006, 1), (41008, 110),
             (41010, 41)]
    for addr, v in vals:
        put(gun, addr, u32(v))
    return units


class Handler(socketserver.BaseRequestHandler):
    def _exact(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.request.recv(n - len(buf))
            if not chunk:
                raise EOFError
            buf += chunk
        return buf

    def handle(self):
        try:
            while True:
                tid, _, length, unit = struct.unpack(">HHHB", self._exact(7))
                pdu = self._exact(length - 1)
                resp = self.answer(unit, pdu)
                self.request.sendall(struct.pack(">HHHB", tid, 0, len(resp) + 1, unit) + resp)
        except (EOFError, OSError):
            pass

    def answer(self, unit, pdu):
        fc = pdu[0]
        mode = self.server.mode
        if fc == 0x2B:
            if mode != "emma" or unit != 0:
                return bytes([0xAB, 1])
            objs = [b"1=EMMA-A02;5=0;8=EMMA", b"1=SCharger-22KT-S0;5=6;8=CHARGER", b"1=SmartAcGun;5=7;8=SmartAcGun"]
            body = bytes([0x2B, 0x0E, 3, 3, 0, 0, len(objs) + 1, 0x87, 1, len(objs)])
            for i, o in enumerate(objs):
                body += bytes([0x88 + i, len(o)]) + o
            return body
        if fc != 3:
            return bytes([fc | 0x80, 1])                 # auch Schreibzugriffe werden abgelehnt
        addr, count = struct.unpack(">HH", pdu[1:5])
        regs = registers(mode).get(unit)
        if regs is None:
            return bytes([0x83, 0x0B])
        if addr not in regs:
            return bytes([0x83, 2])
        words = [regs.get(a, 0) for a in range(addr, addr + count)]
        return bytes([3, count * 2]) + struct.pack(f">{count}H", *words)


class Sim(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, port=0, mode="emma"):
        self.mode = mode
        super().__init__(("127.0.0.1", port), Handler)

    def start(self):
        threading.Thread(target=self.serve_forever, daemon=True).start()
        return self


class OcppWallbox:
    """Minimale Wallbox für den OCPP-Empfang."""

    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), timeout=10)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall((f"GET /SIM HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n"
                        "Sec-WebSocket-Protocol: ocpp1.6\r\n\r\n").encode())
        self.f = self.s.makefile("rb")
        self.status_line = self.f.readline()
        while self.f.readline().strip():
            pass
        self.n = 0

    def _send(self, obj):
        data = json.dumps(obj).encode()
        mask = os.urandom(4)
        head = bytes([0x81])
        head += bytes([0x80 | len(data)]) if len(data) < 126 else bytes([0xFE]) + struct.pack(">H", len(data))
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def _recv(self):
        _, n = self.f.read(2)
        if n == 126:
            n = struct.unpack(">H", self.f.read(2))[0]
        return json.loads(self.f.read(n))

    def call(self, action, payload):
        self.n += 1
        uid = str(self.n)
        self._send([2, uid, action, payload])
        while True:
            m = self._recv()
            if m[0] == 3 and m[1] == uid:
                return m[2]

    def close(self):
        self.f.close()
        self.s.close()


def meter_values(kwh=1500.0):
    sv = [{"value": str(kwh * 1000), "unit": "Wh"},
          {"value": "10900", "measurand": "Power.Active.Import", "unit": "W"}]
    for i in (1, 2, 3):
        sv.append({"value": "231", "measurand": "Voltage", "phase": f"L{i}-N", "unit": "V"})
        sv.append({"value": "15.7", "measurand": "Current.Import", "phase": f"L{i}", "unit": "A"})
    return {"connectorId": 1, "meterValue": [{"timestamp": "2026-01-01T12:00:00Z", "sampledValue": sv}]}


def main():
    if "--ocpp" in sys.argv:
        host, _, port = sys.argv[sys.argv.index("--ocpp") + 1].partition(":")
        w = OcppWallbox(host, int(port or 8887))
        w.call("BootNotification", {"chargePointVendor": "Sim", "chargePointModel": "SCharger-22KT-S0"})
        w.call("StatusNotification", {"connectorId": 1, "status": "Charging", "errorCode": "NoError"})
        kwh = 1500.0
        while True:
            w.call("MeterValues", meter_values(round(kwh, 3)))
            kwh += 0.03
            time.sleep(10)
    mode = "direkt" if "--direkt" in sys.argv else "emma"
    print(f"Simulator ({mode}) auf 127.0.0.1:15021 – Strg+C beendet")
    Sim(15021, mode).serve_forever()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
