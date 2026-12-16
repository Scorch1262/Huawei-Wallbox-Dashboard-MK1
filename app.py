#!/usr/bin/env python3
"""Huawei-Wallbox-Dashboard-MK1: Wallbox-Daten auf einer Webseite im Netzwerk und per MQTT."""

import copy
import json
import os
import signal
import socket
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from wallbox import abfrage, mqtt, ocpp, webui
from wallbox import register as reg
from wallbox.icons import ICON_PNG
from wallbox.modbus import friendly

APP_NAME = "Huawei-Wallbox-Dashboard-MK1"
APP_VERSION = "1.0.0"


def base_dir():
    if os.environ.get("WALLBOX_DIR"):
        return os.environ["WALLBOX_DIR"]
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


DEFAULT_CONFIG = {
    "web": {"port": 8095},
    "wallbox": {"host": "", "port": 502, "profil": "auto", "unit_station": -1, "unit_stecker": -1,
                "intervall_s": 10, "timeout_s": 10, "max_kw": 11.0},
    "ocpp": {"aktiv": False, "port": 8887, "erlaubte_ip": "", "freigeben": True,
             "messwerte_einstellen": True, "intervall_s": 10},
    "mqtt": {"aktiv": False, "host": "", "port": 1883, "benutzer": "", "passwort": "",
             "basis_topic": "huawei_wallbox", "client_id": "huawei-wallbox-dashboard", "retain": True,
             "nur_aenderungen": False, "erzwingen_s": 300, "ausgeschlossen": []},
}
LIMITS = {("web", "port"): (1, 65535), ("wallbox", "port"): (1, 65535), ("wallbox", "intervall_s"): (3, 3600),
          ("wallbox", "timeout_s"): (2, 60), ("wallbox", "unit_station"): (-1, 247),
          ("wallbox", "unit_stecker"): (-1, 247), ("wallbox", "max_kw"): (1, 22), ("ocpp", "port"): (1, 65535),
          ("ocpp", "intervall_s"): (5, 3600), ("mqtt", "port"): (1, 65535), ("mqtt", "erzwingen_s"): (10, 86400)}


def clean_config(new, old):
    """Nur bekannte Schlüssel mit passendem Typ übernehmen; ungültige Werte -> ValueError."""
    out = copy.deepcopy(old)
    if not isinstance(new, dict):
        raise ValueError("Ungültige Daten")
    for sec, defaults in DEFAULT_CONFIG.items():
        part = new.get(sec)
        if not isinstance(part, dict):
            continue
        for key, default in defaults.items():
            if key not in part:
                continue
            v = part[key]
            try:
                if isinstance(default, bool):
                    v = bool(v)
                elif isinstance(default, int):
                    v = int(v)
                elif isinstance(default, float):
                    v = float(str(v).replace(",", "."))
                elif isinstance(default, list):
                    v = [str(x) for x in v if str(x) in reg.KATALOG]
                else:
                    v = str(v).strip()[:200]
            except (ValueError, TypeError):
                raise ValueError(f"{sec}.{key}: ungültiger Wert")
            lo_hi = LIMITS.get((sec, key))
            if lo_hi and not lo_hi[0] <= v <= lo_hi[1]:
                raise ValueError(f"{sec}.{key}: erlaubt ist {lo_hi[0]} bis {lo_hi[1]}")
            out[sec][key] = v
    if out["wallbox"]["profil"] not in ("auto", "smarthems", "direkt"):
        raise ValueError("Unbekanntes Profil")
    topic = out["mqtt"]["basis_topic"].strip("/")
    if not topic or any(c in topic for c in "#+\0"):
        raise ValueError("Basis-Topic ist leer oder enthält # / +")
    if out["ocpp"]["aktiv"] and out["ocpp"]["port"] == out["web"]["port"]:
        raise ValueError("OCPP und Webseite brauchen verschiedene Ports")
    return out


class App:
    def __init__(self, base):
        self.data_dir = os.path.join(base, "daten")
        self.config_path = os.path.join(base, "config.json")
        os.makedirs(self.data_dir, exist_ok=True)
        self.lock = threading.RLock()
        self.logs = deque(maxlen=300)
        self.config = copy.deepcopy(DEFAULT_CONFIG)
        self._load_config()
        self.values, self.stamps, self.source = {}, {}, {}
        self.history = deque(maxlen=20000)            # [zeit, kW]
        self.day = {"datum": "", "kwh": 0.0}
        self.session_start = None
        self._last_power = None                       # (zeit, kW)
        self._load_data()
        self.status = {"verbunden": False, "fehler": "", "profil": "", "station": None, "stecker": None, "letzte": 0}
        self.stopping = threading.Event()
        self.reload = threading.Event()
        self.mqtt = mqtt.MqttPublisher(self.get_config, self.log)
        self.ocpp = ocpp.OcppServer(self.get_config, lambda v: self.update(v, "ocpp"), self.log)

    # -------------------------------------------------------------- Dateien
    def log(self, msg):
        line = f"{time.strftime('%d.%m. %H:%M:%S')}  {msg}"
        self.logs.append(line)
        try:
            print(line, flush=True)
        except (OSError, UnicodeError):
            pass

    def _write_json(self, path, data):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)

    def _load_config(self):
        if not os.path.exists(self.config_path):
            self._write_json(self.config_path, self.config)
            return
        try:
            with open(self.config_path, encoding="utf-8-sig") as f:
                self.config = clean_config(json.load(f), self.config)
        except (OSError, ValueError) as e:
            self.log(f"config.json nicht lesbar ({e}) – Standardwerte aktiv, Datei bleibt unverändert")

    def _load_data(self):
        try:
            with open(os.path.join(self.data_dir, "verlauf.json"), encoding="utf-8") as f:
                d = json.load(f)
            self.history.extend(d.get("verlauf", []))
            self.day.update(d.get("tag", {}))
        except (OSError, ValueError):
            pass

    def save_data(self):
        with self.lock:
            d = {"verlauf": list(self.history), "tag": dict(self.day)}
        try:
            self._write_json(os.path.join(self.data_dir, "verlauf.json"), d)
        except OSError as e:
            self.log(f"Verlauf nicht gespeichert: {e}")

    def get_config(self):
        return self.config

    def set_config(self, new):
        with self.lock:
            data = copy.deepcopy(new)
            m = data.get("mqtt")
            if isinstance(m, dict) and not m.get("passwort") and not m.pop("passwort_loeschen", False):
                m.pop("passwort", None)                    # leer = unverändert
            cfg = clean_config(data, self.config)
            old = self.config
            self._write_json(self.config_path, cfg)
            self.config = cfg
        if old["wallbox"] != cfg["wallbox"]:
            self.values, self.stamps, self.source = {}, {}, {}
            self.status.update(verbunden=False, fehler="", profil="", station=None, stecker=None)
            self.reload.set()
        if old["ocpp"] != cfg["ocpp"]:
            self.ocpp.reload()
        if old["mqtt"] != cfg["mqtt"]:
            added = set(cfg["mqtt"]["ausgeschlossen"]) - set(old["mqtt"]["ausgeschlossen"])
            back = set(old["mqtt"]["ausgeschlossen"]) - set(cfg["mqtt"]["ausgeschlossen"])
            self.mqtt.exclude_topics([self.topic(k) for k in added], cfg["mqtt"]["retain"])
            self.mqtt.forget_topics([self.topic(k) for k in back])
            if {k: v for k, v in old["mqtt"].items() if k != "ausgeschlossen"} != \
                    {k: v for k, v in cfg["mqtt"].items() if k != "ausgeschlossen"}:
                self.mqtt.reload()

    # -------------------------------------------------------------- Werte
    @staticmethod
    def topic(key):
        return f"{reg.KATALOG[key][2]}/{key}"

    def update(self, new, source):
        with self.lock:
            now = time.time()
            new = {k: v for k, v in new.items() if k in reg.KATALOG}
            if "status_code" in new:
                code = new["status_code"]
                if source != "direkt":
                    new.setdefault("status", reg.STATUS.get(code, f"Code {code}"))
                    new["fahrzeug_verbunden"] = code not in (0, 7, 9) if code != 5 else None
                else:
                    new.setdefault("status", f"Code {code}")
            if "leistung_kw" in new:
                p = float(new["leistung_kw"])
                new["laedt"] = p > 0.1
                self._integrate(now, p)
            if "energie_gesamt_kwh" in new and source != "ocpp":
                self._session(new)
            new = {k: v for k, v in new.items() if v is not None}
            new["energie_heute_kwh"] = round(self.day["kwh"], 3)
            for k, v in new.items():
                self.values[k], self.stamps[k], self.source[k] = v, now, source
            fresh = now - max(30, 3 * self.config["wallbox"]["intervall_s"],
                              3 * self.config["ocpp"]["intervall_s"])
            items = [(self.topic(k), self.values[k]) for k in self.values if self.stamps[k] >= fresh]
        self.mqtt.publish_values(items)

    def _integrate(self, now, power):
        today = time.strftime("%Y-%m-%d")
        if self.day["datum"] != today:
            self.day.update(datum=today, kwh=0.0)
        last = self._last_power
        max_gap = max(120, 3 * self.config["wallbox"]["intervall_s"])
        if last and 0 < now - last[0] <= max_gap:
            self.day["kwh"] += (last[1] + power) / 2 * (now - last[0]) / 3600
        self._last_power = (now, power)
        if not self.history or now - self.history[-1][0] >= 15:
            self.history.append([int(now), round(power, 2)])

    def _session(self, new):
        """Energie seit dem Anstecken aus dem Gesamtzähler."""
        connected = new.get("fahrzeug_verbunden", self.values.get("fahrzeug_verbunden"))
        total = new["energie_gesamt_kwh"]
        if connected:
            if self.session_start is None:
                self.session_start = total
            new["energie_sitzung_kwh"] = round(max(0.0, total - self.session_start), 3)
        elif connected is False:
            self.session_start = None

    def snapshot(self):
        with self.lock:
            now = time.time()
            limit = max(30, 3 * self.config["wallbox"]["intervall_s"], 3 * self.config["ocpp"]["intervall_s"])
            excluded = set(self.config["mqtt"]["ausgeschlossen"])
            rows = [{"key": k, "name": name, "einheit": unit, "gruppe": group, "topic": self.topic(k),
                     "wert": self.values.get(k), "quelle": self.source.get(k, ""),
                     "alt": k in self.stamps and now - self.stamps[k] > limit, "mqtt": k not in excluded}
                    for k, (name, unit, group) in reg.KATALOG.items()]
            return {"version": APP_VERSION, "werte": rows, "status": dict(self.status),
                    "ocpp": dict(self.ocpp.state), "mqtt": dict(self.mqtt.state),
                    "max_kw": self.config["wallbox"]["max_kw"], "basis": self.config["mqtt"]["basis_topic"].strip("/"),
                    "eingerichtet": bool(self.config["wallbox"]["host"] or self.config["ocpp"]["aktiv"])}

    # -------------------------------------------------------------- Modbus-Schleife
    def poll_loop(self):
        reader, last_save = None, time.time()
        while not self.stopping.is_set():
            if self.reload.is_set():
                self.reload.clear()
                if reader:
                    reader.close()
                    reader = None
            cfg = dict(self.config["wallbox"])
            wait = cfg["intervall_s"]
            if time.time() - last_save > 300:
                self.save_data()
                last_save = time.time()
            if not cfg["host"]:
                self.reload.wait(1)
                continue
            try:
                if reader is None:
                    found = abfrage.detect(cfg, self.log)
                    if self.reload.is_set():
                        continue
                    if not found:
                        raise RuntimeError("Erreichbar, aber keine Wallbox-Register gefunden – "
                                           "Diagnose ausführen oder OCPP verwenden")
                    self.log(f"Erkannt: Profil {found['profil']}, Station-Unit {found['station']}, "
                             f"Anschluss-Unit {found['stecker']}")
                    reader = abfrage.Reader(cfg, found, self.log)
                    self.status.update(profil=found["profil"], station=found["station"], stecker=found["stecker"])
                values = reader.poll()
                if self.reload.is_set():
                    continue
                self.update(values, reader.found["profil"])
                self.status.update(verbunden=True, fehler="", letzte=time.time())
            except Exception as e:  # noqa: BLE001 – die Abfrage darf nie enden
                msg = friendly(e)
                if self.status["fehler"] != msg:
                    self.log(f"Wallbox: {msg}")
                self.status.update(verbunden=False, fehler=msg)
                if reader:
                    reader.close()
                    if not reader.client.connected and "Keine Werte" in msg:
                        reader = None
                wait = max(wait, 15)
            self.reload.wait(wait)
        if reader:
            reader.close()

    def start(self):
        self.mqtt.start()
        self.ocpp.start()
        threading.Thread(target=self.poll_loop, daemon=True, name="Modbus").start()

    def stop(self):
        self.stopping.set()
        self.reload.set()
        self.ocpp.stop()
        self.mqtt.stop()
        self.save_data()


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        timeout = 30

        def log_message(self, *args):
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode() if ctype.startswith("application/json") else body.encode()
            self.send_response(code)
            for k, v in [("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"),
                         ("X-Content-Type-Options", "nosniff")] + (extra or []):
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = urlsplit(self.path).path
            if path in ("/", "/index.html"):
                return self._send(200, webui.PAGE.replace("__VERSION__", APP_VERSION), "text/html; charset=utf-8")
            if path in ("/apple-touch-icon.png", "/favicon.png", "/favicon.ico"):
                return self._send(200, ICON_PNG, "image/png")
            if path == "/api/werte":
                return self._send(200, app.snapshot())
            if path == "/api/verlauf":
                with app.lock:
                    data = [p for p in app.history if p[0] > time.time() - 72 * 3600]
                return self._send(200, data)
            if path == "/api/config":
                c = copy.deepcopy(app.config)
                c["mqtt"]["passwort_gesetzt"] = bool(c["mqtt"].pop("passwort"))
                return self._send(200, c)
            if path == "/api/protokoll":
                return self._send(200, list(app.logs))
            if path == "/api/diagnose.txt":
                cfg = app.config["wallbox"]
                if not cfg["host"]:
                    return self._send(200, "Keine IP-Adresse eingestellt.\n", "text/plain; charset=utf-8")
                return self._send(200, abfrage.report(cfg, app.log), "text/plain; charset=utf-8",
                                  [("Content-Disposition", 'attachment; filename="wallbox-diagnose.txt"')])
            self._send(404, {"fehler": "nicht gefunden"})

        def do_POST(self):
            # Schutz vor fremden Webseiten: nur JSON von der eigenen Seite
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host"):
                return self._send(403, {"ok": False, "fehler": "Fremde Herkunft"})
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._send(415, {"ok": False, "fehler": "Nur JSON"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if not 0 < n <= 100_000:
                    raise ValueError("Ungültige Länge")
                data = json.loads(self.rfile.read(n))
                if urlsplit(self.path).path != "/api/config":
                    return self._send(404, {"ok": False})
                app.set_config(data)
                app.log("Einstellungen gespeichert")
                self._send(200, {"ok": True})
            except (ValueError, OSError) as e:
                self._send(400, {"ok": False, "fehler": str(e)})

    return Handler


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"


def local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def main():
    if "--version" in sys.argv:
        print(APP_NAME, APP_VERSION)
        return 0
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    app = App(base_dir())
    port = app.config["web"]["port"]
    try:
        server = Server(("", port), make_handler(app))
    except OSError as e:
        app.log(f"Port {port} ist belegt ({e}). In config.json unter web.port ändern.")
        if getattr(sys, "frozen", False) and sys.stdin and sys.stdin.isatty():
            input("Enter zum Beenden ...")
        return 1
    app.start()
    app.log(f"{APP_NAME} {APP_VERSION}")
    app.log(f"Webseite: http://{local_ip()}:{port}/   (Änderung des Web-Ports wirkt nach Neustart)")

    def _term(*_):
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, _term)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.stop()
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
