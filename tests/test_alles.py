import json
import os
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import app as application                      # noqa: E402
import mini_broker                             # noqa: E402
import wallbox_simulator as sim                # noqa: E402
from wallbox import abfrage, mqtt, ocpp        # noqa: E402


def cfg(port, **kw):
    c = dict(application.DEFAULT_CONFIG["wallbox"], host="127.0.0.1", port=port, timeout_s=3)
    c.update(kw)
    return c


def wait(cond, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


class Modbus(unittest.TestCase):
    def run_sim(self, mode):
        s = sim.Sim(0, mode).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        return s.server_address[1]

    def read(self, mode, **kw):
        c = cfg(self.run_sim(mode), **kw)
        found = abfrage.detect(c, lambda m: None)
        r = abfrage.Reader(c, found, lambda m: None)
        self.addCleanup(r.close)
        return found, r.poll()

    def test_geraeteliste(self):
        found, v = self.read("emma")
        self.assertEqual(found, {"profil": "smarthems", "station": 6, "stecker": 7})
        self.assertEqual(v["modell"], "SCharger-22KT-S0")
        self.assertEqual(v["status_code"], 3)
        self.assertEqual(v["wlan_dbm"], -61)
        self.assertAlmostEqual(v["leistung_kw"], 10.9, delta=0.3)

    def test_suche_ohne_geraeteliste(self):
        found, v = self.read("ohne_liste")
        self.assertEqual((found["station"], found["stecker"]), (6, 7))
        self.assertIn("spannung_l3", v)

    def test_direkt(self):
        found, v = self.read("direkt")
        self.assertEqual(found, {"profil": "direkt", "station": 1, "stecker": None})
        self.assertAlmostEqual(v["strom_l1"], 15.7, delta=0.3)

    def test_diagnose(self):
        text = abfrage.report(cfg(self.run_sim("direkt")), lambda m: None)
        self.assertIn("4108 leistung_kw", text)


class Programm(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.app = application.App(d.name)
        self.server = application.Server(("127.0.0.1", 0), application.make_handler(self.app))
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.app.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.addCleanup(self.app.stop)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"

    def post(self, data, **headers):
        req = urllib.request.Request(self.url + "/api/config", json.dumps(data).encode(),
                                     {"Content-Type": "application/json", **headers})
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.load(r)

    def get(self, path):
        with urllib.request.urlopen(self.url + path, timeout=5) as r:
            return r.read().decode()

    def test_schutz_und_passwort(self):
        with self.assertRaises(urllib.error.HTTPError):
            self.post({"mqtt": {"host": "x"}}, Origin="http://fremd.example")
        with self.assertRaises(urllib.error.HTTPError):
            self.post({"web": {"port": 99999}})
        self.post({"mqtt": {"passwort": "geheim"}})
        self.assertNotIn("geheim", self.get("/api/config"))
        self.post({"mqtt": {"passwort": "", "benutzer": "a"}})
        self.assertEqual(self.app.config["mqtt"]["passwort"], "geheim")

    def test_ocpp_und_mqtt_topics(self):
        sent = []
        self.app.mqtt.publish_values = lambda items: sent.append(dict(items))
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        self.post({"ocpp": {"aktiv": True, "port": port}})
        self.assertTrue(wait(lambda: any(f"Port {port}" in line for line in self.app.logs)))
        box = sim.OcppWallbox("127.0.0.1", port)
        self.addCleanup(box.close)
        self.assertIn(b"101", box.status_line)
        self.assertEqual(box.call("BootNotification", {"chargePointModel": "M"})["status"], "Accepted")
        box.call("StatusNotification", {"connectorId": 1, "status": "Charging"})
        self.assertEqual(box.call("StartTransaction", {"meterStart": 1499000})["idTagInfo"]["status"], "Accepted")
        box.call("MeterValues", sim.meter_values(1500.0))
        self.assertTrue(wait(lambda: self.app.values.get("leistung_kw") == 10.9))
        self.assertEqual(self.app.values["energie_sitzung_kwh"], 1.0)
        self.assertEqual(sent[-1]["laden/spannung_l2"], 231.0)
        self.assertEqual(sent[-1]["laden/status"], "Lädt")

    def test_fremde_ip_wird_abgewiesen(self):
        server = ocpp.OcppServer(lambda: {"ocpp": {"erlaubte_ip": "10.0.0.1"}}, lambda v: None, lambda m: None)
        import socket
        a, b = socket.socketpair()
        self.addCleanup(b.close)
        server._client(a, "10.0.0.2")
        self.assertEqual(b.recv(100), b"")

    def test_modbus_bis_webseite(self):
        s = sim.Sim(0, "emma").start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.post({"wallbox": {"host": "127.0.0.1", "port": s.server_address[1], "intervall_s": 3}})
        self.assertTrue(wait(lambda: self.app.status["verbunden"]))
        data = json.loads(self.get("/api/werte"))
        rows = {r["key"]: r for r in data["werte"]}
        self.assertEqual(rows["status"]["wert"], "Lädt")
        self.assertEqual(rows["leistung_kw"]["topic"], "laden/leistung_kw")
        self.assertIn("Huawei Wallbox", self.get("/"))


class Mqtt(unittest.TestCase):
    def test_einzelne_topics_beim_broker(self):
        broker = mini_broker.MiniBroker().start()
        self.addCleanup(broker.stop)
        got = {}
        sub = mqtt.MqttConnection("127.0.0.1", broker.port, "leser")
        sub.connect()
        self.addCleanup(sub.disconnect)
        sub.subscribe(["wb/#"])

        def read():
            buf = b""
            try:
                while True:
                    data = sub.sock.recv(4096)
                    if not data:
                        return
                    packets, buf = mqtt.parse_packets(buf + data)
                    for head, body in packets:
                        if head >> 4 == 3:
                            topic, payload, _, _ = mqtt.parse_publish(head, body)
                            got[topic] = payload.decode()
            except OSError:
                pass

        threading.Thread(target=read, daemon=True).start()
        c = dict(application.DEFAULT_CONFIG["mqtt"], aktiv=True, host="127.0.0.1", port=broker.port,
                 basis_topic="wb", ausgeschlossen=["laden/strom_l1"])
        pub = mqtt.MqttPublisher(lambda: {"mqtt": c}, lambda m: None)
        pub.start()
        self.addCleanup(pub.stop)
        self.assertTrue(wait(lambda: pub.state["verbunden"]))
        pub.publish_values([("laden/leistung_kw", 10.9), ("laden/laedt", True), ("laden/strom_l1", 15.7)])
        self.assertTrue(wait(lambda: "wb/laden/laedt" in got))
        self.assertEqual(got["wb/laden/leistung_kw"], "10.9")
        self.assertEqual(got["wb/laden/laedt"], "1")
        self.assertNotIn("wb/laden/strom_l1", got)


if __name__ == "__main__":
    unittest.main()
