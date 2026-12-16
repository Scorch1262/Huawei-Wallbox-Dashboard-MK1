"""Kleiner OCPP-1.6J-Empfänger (WebSocket) als zweiter Weg zu den Wallbox-Daten.

Die Wallbox verbindet sich selbst hierher (ws://<PC>:8887/). Das Programm startet oder stoppt
keine Ladung. Gesendet werden nur Antworten, TriggerMessage (Werte anfordern) und - abschaltbar -
ChangeConfiguration für den Messwert-Versand.
"""

import base64
import hashlib
import itertools
import json
import socket
import struct
import threading
import time
from datetime import datetime, timezone

GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MEASURANDS = ("Energy.Active.Import.Register,Power.Active.Import,Current.Import,Voltage,"
              "Current.Offered,Temperature,SoC")
STATUS = {"Available": (0, "Bereit"), "Preparing": (1, "Fahrzeug angesteckt"), "Charging": (3, "Lädt"),
          "SuspendedEVSE": (6, "Pausiert (Wallbox)"), "SuspendedEV": (1, "Pausiert (Fahrzeug)"),
          "Finishing": (4, "Ladung beendet"), "Reserved": (2, "Reserviert"), "Unavailable": (9, "Nicht verfügbar"),
          "Faulted": (5, "Störung")}


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_meter_values(meter_values):
    """OCPP-Messwerte -> Katalog-Schlüssel."""
    out, power_phases = {}, {}
    for mv in meter_values or []:
        for s in mv.get("sampledValue", []):
            try:
                v = float(s["value"])
            except (KeyError, ValueError, TypeError):
                continue
            m = s.get("measurand", "Energy.Active.Import.Register")
            unit = s.get("unit", "")
            phase = (s.get("phase") or "").split("-")[0]
            idx = {"L1": 1, "L2": 2, "L3": 3}.get(phase)
            if m == "Voltage" and idx:
                out[f"spannung_l{idx}"] = v
            elif m == "Current.Import" and idx:
                out[f"strom_l{idx}"] = v
            elif m == "Power.Active.Import":
                kw = v if unit == "kW" else v / 1000.0
                if idx:
                    power_phases[idx] = kw
                else:
                    out["leistung_kw"] = round(kw, 3)
            elif m == "Energy.Active.Import.Register" and not idx:
                out["energie_gesamt_kwh"] = v if unit == "kWh" else v / 1000.0
            elif m == "Current.Offered":
                out["angebotener_strom_a"] = v
            elif m == "Temperature":
                out["temperatur"] = v
            elif m == "SoC":
                out["fahrzeug_soc"] = v
    if power_phases and "leistung_kw" not in out:
        out["leistung_kw"] = round(sum(power_phases.values()), 3)
    return out


class Session:
    def __init__(self, server, sock, ip):
        self.server, self.sock, self.ip = server, sock, ip
        self.lock = threading.Lock()
        self.ids = itertools.count(1)

    def send_frame(self, opcode, data):
        n = len(data)
        head = bytes([0x80 | opcode])
        if n < 126:
            head += bytes([n])
        elif n < 65536:
            head += bytes([126]) + struct.pack(">H", n)
        else:
            head += bytes([127]) + struct.pack(">Q", n)
        with self.lock:
            self.sock.sendall(head + data)

    def send(self, msg):
        self.send_frame(1, json.dumps(msg).encode())

    def call(self, action, payload):
        self.send([2, f"d{next(self.ids)}", action, payload])


class OcppServer(threading.Thread):
    def __init__(self, cfg_getter, on_values, log):
        super().__init__(daemon=True, name="OCPP")
        self.cfg_getter, self.on_values, self.log = cfg_getter, on_values, log
        self.session = None
        self.state = {"aktiv": False, "verbunden": False, "adresse": "", "fehler": "", "letzte": 0}
        self._halt = threading.Event()
        self._srv = None
        self.meter_start = None
        self.tx = int(time.time()) % 1000000

    def stop(self):
        self._halt.set()
        self._close_server()

    def reload(self):
        self._close_server()

    def _close_server(self):
        for s in (self._srv, self.session.sock if self.session else None):
            if s:
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    s.close()
                except OSError:
                    pass

    def run(self):
        while not self._halt.is_set():
            c = self.cfg_getter()["ocpp"]
            self.state["aktiv"] = c["aktiv"]
            if not c["aktiv"]:
                self._halt.wait(1)
                continue
            try:
                srv = socket.socket()
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    srv.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                else:
                    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                srv.bind(("", c["port"]))
                srv.listen(4)
                srv.settimeout(1)
                self._srv = srv
                self.state["fehler"] = ""
                self.log(f"OCPP wartet auf Port {c['port']}")
                while not self._halt.is_set() and self.cfg_getter()["ocpp"] == c:
                    try:
                        sock, addr = srv.accept()
                    except socket.timeout:
                        continue
                    threading.Thread(target=self._client, args=(sock, addr[0]), daemon=True).start()
                self._close_server()
            except OSError as e:
                if self.cfg_getter()["ocpp"] == c and not self._halt.is_set():
                    self.state["fehler"] = f"Port {c['port']}: {e}"
                    self._halt.wait(5)

    # ------------------------------------------------------------------
    def _client(self, sock, ip):
        allowed = self.cfg_getter()["ocpp"]["erlaubte_ip"]
        s = None
        try:
            if allowed and ip != allowed:
                self.log(f"OCPP: Verbindung von {ip} abgewiesen (erlaubt ist {allowed})")
                return
            sock.settimeout(10)
            f = sock.makefile("rb")
            headers = {}
            f.readline(2000)
            for _ in range(60):
                line = f.readline(4000).decode("latin-1").strip()
                if not line:
                    break
                k, _, v = line.partition(":")
                headers[k.strip().lower()] = v.strip()
            key = headers.get("sec-websocket-key")
            if not key:
                return
            accept = base64.b64encode(hashlib.sha1((key + GUID).encode()).digest()).decode()
            proto = "Sec-WebSocket-Protocol: ocpp1.6\r\n" if "ocpp1.6" in headers.get("sec-websocket-protocol", "") else ""
            sock.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                          f"Sec-WebSocket-Accept: {accept}\r\n{proto}\r\n").encode())
            sock.settimeout(900)
            s = Session(self, sock, ip)
            old, self.session = self.session, s
            if old:
                try:
                    old.sock.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            self.state.update(verbunden=True, adresse=ip, letzte=time.time())
            self.log(f"OCPP: Wallbox verbunden ({ip})")
            self._setup(s)
            buf = b""
            while not self._halt.is_set():
                b1, b2 = self._exact(f, 2)
                n = b2 & 0x7F
                if n == 126:
                    n = struct.unpack(">H", self._exact(f, 2))[0]
                elif n == 127:
                    n = struct.unpack(">Q", self._exact(f, 8))[0]
                if n > 1_000_000 or len(buf) + n > 1_000_000:
                    break
                mask = self._exact(f, 4) if b2 & 0x80 else b""
                data = self._exact(f, n)
                if mask:
                    data = bytes(x ^ mask[i % 4] for i, x in enumerate(data))
                op = b1 & 0x0F
                if op == 8:
                    break
                if op == 9:
                    s.send_frame(10, data)
                    continue
                if op in (0, 1):
                    buf += data
                    if b1 & 0x80:
                        msg, buf = buf, b""
                        self._message(s, msg)
        except (OSError, ValueError, EOFError):
            pass
        finally:
            try:
                sock.close()
            except OSError:
                pass
            if s and self.session is s:
                self.session = None
                self.state["verbunden"] = False
                self.log("OCPP: Verbindung beendet")

    @staticmethod
    def _exact(f, n):
        data = f.read(n)
        if data is None or len(data) < n:
            raise EOFError
        return data

    def _setup(self, s):
        c = self.cfg_getter()["ocpp"]
        if c["messwerte_einstellen"]:
            s.call("ChangeConfiguration", {"key": "MeterValuesSampledData", "value": MEASURANDS})
            s.call("ChangeConfiguration", {"key": "MeterValueSampleInterval", "value": str(c["intervall_s"])})
        for what in ("BootNotification", "StatusNotification", "MeterValues"):
            s.call("TriggerMessage", {"requestedMessage": what})

    def _message(self, s, raw):
        try:
            msg = json.loads(raw.decode("utf-8"))
            kind = msg[0]
        except (ValueError, IndexError, TypeError, KeyError):
            return
        self.state["letzte"] = time.time()
        if kind != 2 or len(msg) < 4 or not isinstance(msg[3], dict):
            return
        _, uid, action, p = msg[:4]
        free = "Accepted" if self.cfg_getter()["ocpp"]["freigeben"] else "Invalid"
        out, values = {}, {}
        if action == "BootNotification":
            out = {"status": "Accepted", "currentTime": now_iso(), "interval": 60}
            values = {"modell": p.get("chargePointModel"), "software": p.get("firmwareVersion"),
                      "seriennummer": p.get("chargePointSerialNumber") or p.get("chargeBoxSerialNumber")}
        elif action == "Heartbeat":
            out = {"currentTime": now_iso()}
        elif action == "StatusNotification":
            if p.get("connectorId", 1) != 0:
                code, text = STATUS.get(p.get("status"), (None, p.get("status")))
                values = {"status_code": code, "status": text}
        elif action == "MeterValues":
            values = parse_meter_values(p.get("meterValue"))
            if self.meter_start is not None and "energie_gesamt_kwh" in values:
                values["energie_sitzung_kwh"] = round(max(0, values["energie_gesamt_kwh"] - self.meter_start), 3)
        elif action == "Authorize":
            out = {"idTagInfo": {"status": free}}
        elif action == "StartTransaction":
            self.tx += 1
            self.meter_start = float(p.get("meterStart", 0)) / 1000.0
            out = {"transactionId": self.tx, "idTagInfo": {"status": free}}
        elif action == "StopTransaction":
            if self.meter_start is not None and "meterStop" in p:
                values = {"energie_sitzung_kwh": round(float(p["meterStop"]) / 1000.0 - self.meter_start, 3),
                          "leistung_kw": 0.0}
            self.meter_start = None
            out = {"idTagInfo": {"status": "Accepted"}}
        elif action == "DataTransfer":
            out = {"status": "Accepted"}
        s.send([3, uid, out])
        values = {k: v for k, v in values.items() if v is not None}
        if values:
            self.on_values(values)
