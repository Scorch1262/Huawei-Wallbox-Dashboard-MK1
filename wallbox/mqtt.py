"""Minimaler MQTT-3.1.1-Client (nur Senden, QoS 0) ohne Fremdbibliotheken.

- Benutzername/Passwort
- Last Will: <basis>/status = offline (retained), nach Verbindung online
- automatischer Neuaufbau der Verbindung
"""

import socket
import struct
import threading
import time

from .modbus import friendly


def _enc_str(s):
    b = s.encode("utf-8")
    return struct.pack(">H", len(b)) + b


def _enc_len(n):
    out = bytearray()
    while True:
        d = n % 128
        n //= 128
        if n:
            d |= 0x80
        out.append(d)
        if not n:
            return bytes(out)


CONNACK_TEXT = {
    1: "Protokollversion abgelehnt",
    2: "Client-ID abgelehnt",
    3: "Broker nicht verfügbar",
    4: "Benutzername oder Passwort falsch",
    5: "Nicht autorisiert",
}


class MqttError(Exception):
    pass


class MqttConnection:
    def __init__(self, host, port, client_id, user="", password="", keepalive=60,
                 will_topic=None, will_payload=b"offline", timeout=5.0):
        self.host, self.port = host, int(port)
        self.client_id = client_id
        self.user, self.password = user, password
        self.keepalive = keepalive
        self.will_topic, self.will_payload = will_topic, will_payload
        self.timeout = timeout
        self.sock = None
        self.lock = threading.Lock()
        self.last_tx = 0

    def connect(self):
        s = socket.create_connection((self.host, self.port), timeout=self.timeout)
        s.settimeout(self.timeout)
        flags = 0x02  # clean session
        payload = _enc_str(self.client_id)
        if self.will_topic:
            flags |= 0x04 | 0x20  # Will, QoS0, Retain
            payload += _enc_str(self.will_topic) + struct.pack(">H", len(self.will_payload)) + self.will_payload
        if self.user:
            flags |= 0x80
            payload += _enc_str(self.user)
            if self.password:
                flags |= 0x40
                payload += _enc_str(self.password)
        var = _enc_str("MQTT") + bytes([4, flags]) + struct.pack(">H", self.keepalive)
        body = var + payload
        s.sendall(b"\x10" + _enc_len(len(body)) + body)
        resp = b""
        while len(resp) < 4:
            chunk = s.recv(4 - len(resp))
            if not chunk:
                s.close()
                raise MqttError("Broker hat die Verbindung geschlossen")
            resp += chunk
        if resp[0] != 0x20:
            s.close()
            raise MqttError("Ungültige Antwort vom Broker")
        if resp[3] != 0:
            s.close()
            raise MqttError(CONNACK_TEXT.get(resp[3], f"Verbindung abgelehnt (Code {resp[3]})"))
        s.settimeout(None)
        self.sock = s
        self.last_tx = time.time()

    def publish(self, topic, payload, retain=False):
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        body = _enc_str(topic) + payload
        hdr = 0x30 | (0x01 if retain else 0)
        pkt = bytes([hdr]) + _enc_len(len(body)) + body
        with self.lock:
            if not self.sock:
                raise MqttError("nicht verbunden")
            self.sock.sendall(pkt)
            self.last_tx = time.time()

    def subscribe(self, topics, packet_id=1):
        """Abonniert Topics mit QoS 0."""
        body = struct.pack(">H", packet_id)
        for t in topics:
            body += _enc_str(t) + b"\x00"
        pkt = b"\x82" + _enc_len(len(body)) + body
        with self.lock:
            if not self.sock:
                raise MqttError("nicht verbunden")
            self.sock.sendall(pkt)
            self.last_tx = time.time()

    def puback(self, packet_id):
        with self.lock:
            if self.sock:
                self.sock.sendall(b"\x40\x02" + struct.pack(">H", packet_id))

    def ping(self):
        with self.lock:
            if self.sock:
                self.sock.sendall(b"\xc0\x00")
                self.last_tx = time.time()

    def disconnect(self):
        with self.lock:
            if self.sock:
                try:
                    self.sock.sendall(b"\xe0\x00")
                except OSError:
                    pass
                try:
                    self.sock.close()
                except OSError:
                    pass
            self.sock = None


class MqttPublisher(threading.Thread):
    """Hält die Verbindung zum Broker und veröffentlicht die Werte."""

    def __init__(self, cfg_getter, log, subscriptions=None, on_message=None):
        super().__init__(daemon=True, name="MQTT")
        self.cfg_getter = cfg_getter
        self.log = log
        self.subscriptions = subscriptions or (lambda: [])     # -> Liste von Topics
        self.on_message = on_message                            # (topic, payload_bytes)
        self.conn = None
        self.state = {"verbunden": False, "fehler": "", "gesendet": 0, "letzte_sendung": 0}
        self._stop = threading.Event()
        self._reload = threading.Event()
        self._last_sent = {}      # topic -> (payload, zeit)
        self._lock = threading.Lock()
        self._pending = None      # zuletzt übergebene Werte (nur der neueste Stand zählt)
        self._clear = []          # Topics, deren gespeicherter Wert beim Broker gelöscht werden soll
        self._has_pending = threading.Event()

    def stop(self):
        self._stop.set()
        self._reload.set()
        if self.conn:
            self._publish_raw(self._status_topic(), "offline", True)
            self.conn.disconnect()

    def reload(self):
        self._reload.set()

    def _status_topic(self):
        return self.cfg_getter()["mqtt"]["basis_topic"].strip("/") + "/status"

    def run(self):
        backoff = 2
        while not self._stop.is_set():
            c = self.cfg_getter()["mqtt"]
            if not c["aktiv"] or not c["host"]:
                self.state.update(verbunden=False, fehler="" if not c["aktiv"] else "Kein Broker eingestellt")
                self._reload.wait(2)
                self._reload.clear()
                continue
            try:
                self.conn = MqttConnection(c["host"], c["port"], c["client_id"], c["benutzer"], c["passwort"],
                                           keepalive=60, will_topic=self._status_topic())
                self.conn.connect()
                self.conn.publish(self._status_topic(), "online", retain=True)
                subs = [t for t in self.subscriptions() if t]
                if subs:
                    self.conn.subscribe(subs)
                    self.log(f"MQTT abonniert: {', '.join(subs)}")
                with self._lock:
                    self._last_sent = {}
                self.state.update(verbunden=True, fehler="")
                self.log(f"MQTT verbunden mit {c['host']}:{c['port']}")
                backoff = 2
                self._serve()
            except Exception as e:  # noqa: BLE001 – der Thread darf nie sterben
                msg = str(e) if isinstance(e, MqttError) else friendly(e).replace(" und Modbus TCP in der FusionSolar-App freigeben", " – läuft der Broker?")
                if self._stop.is_set():
                    break                          # Programmende, kein Fehler
                if self.state.get("fehler") != msg:
                    self.log(f"MQTT: {msg}")
                self.state.update(verbunden=False, fehler=msg)
            finally:
                if self.conn:
                    self.conn.disconnect()
                self.conn = None
                self.state["verbunden"] = False
            if self._reload.is_set():
                self._reload.clear()
                continue
            self._reload.wait(backoff)
            self._reload.clear()
            backoff = min(backoff * 2, 60)

    def _serve(self):
        """Hält die Verbindung (Ping, Erkennen eines Abbruchs)."""
        sock = self.conn.sock
        sock.settimeout(0.2)
        buf = b""
        while not self._stop.is_set() and not self._reload.is_set():
            try:
                data = sock.recv(65536)
                if data == b"":
                    raise MqttError("Broker hat die Verbindung getrennt")
                buf += data
                if len(buf) > 2_000_000:
                    raise MqttError("Empfangspuffer übergelaufen")
                packets, buf = parse_packets(buf)
                for head, body in packets:
                    if head >> 4 == 3:                     # PUBLISH
                        topic, payload, qos, pid = parse_publish(head, body)
                        if qos == 1 and pid is not None:
                            self.conn.puback(pid)
                        if self.on_message:
                            try:
                                self.on_message(topic, payload)
                            except Exception as e:  # noqa: BLE001
                                self.log(f"MQTT-Nachricht {topic}: {e}")
            except socket.timeout:
                pass
            if self._has_pending.is_set():
                with self._lock:
                    items, self._pending = self._pending, None
                    clear, self._clear = self._clear, []
                    self._has_pending.clear()
                for i, sfx in enumerate(clear):
                    try:
                        sock.settimeout(10)
                        self.conn.publish(self._topic(sfx), "", retain=True)
                        sock.settimeout(0.2)
                    except (OSError, MqttError):
                        with self._lock:      # nach dem Neuverbinden erneut versuchen
                            self._clear = list(dict.fromkeys(clear[i:] + self._clear))
                            self._has_pending.set()
                        raise
                if items:
                    sock.settimeout(10)
                    self._send_items(items)
                    sock.settimeout(0.2)
            if time.time() - self.conn.last_tx > 30:
                self.conn.ping()
        if self._reload.is_set():
            try:
                self.conn.publish(self._status_topic(), "offline", retain=True)
            except (OSError, MqttError):
                pass

    def _publish_raw(self, topic, payload, retain):
        try:
            if self.conn and self.conn.sock:
                self.conn.publish(topic, payload, retain)
                return True
        except (OSError, MqttError):
            pass
        return False

    # ------------------------------------------------------------------
    def exclude_topics(self, suffixes, clear_retained=True):
        """Abgewählte Topics: beim Broker gespeicherten Wert löschen (leere retained-Nachricht)."""
        with self._lock:
            for sfx in suffixes:
                self._last_sent.pop(self._topic(sfx), None)
            if clear_retained and suffixes:
                self._clear = list(dict.fromkeys(self._clear + list(suffixes)))
                self._has_pending.set()

    def forget_topics(self, suffixes):
        """Wieder gewählte Topics: beim nächsten Durchlauf sicher senden (auch bei „nur Änderungen“)."""
        with self._lock:
            for sfx in suffixes:
                self._last_sent.pop(self._topic(sfx), None)

    def _topic(self, suffix):
        return f"{self.cfg_getter()['mqtt']['basis_topic'].strip('/')}/{suffix}"

    def publish_values(self, items):
        """items: Liste (topic_suffix, wert). Blockiert nie – gesendet wird im MQTT-Thread."""
        with self._lock:
            self._pending = list(items)
            self._has_pending.set()

    def _send_items(self, items):
        """Sendet je Wert ein eigenes Topic (läuft im MQTT-Thread)."""
        c = self.cfg_getter()["mqtt"]
        if not self.conn:
            return
        base = c["basis_topic"].strip("/")
        now = time.time()
        only_changes = c["nur_aenderungen"]
        force = float(c["erzwingen_s"])
        excluded = set(c.get("ausgeschlossen") or ())   # nochmals beim Senden: Auswahl kann sich gerade geändert haben
        n = 0
        for suffix, val in items:
            if val is None or suffix in excluded:
                continue
            if isinstance(val, bool):
                payload = "1" if val else "0"
            elif isinstance(val, float):
                payload = (f"{val:.3f}".rstrip("0").rstrip(".")) or "0"
            else:
                payload = str(val)
            topic = f"{base}/{suffix}"
            with self._lock:
                prev = self._last_sent.get(topic)
                if only_changes and prev and prev[0] == payload and now - prev[1] < force:
                    continue
            self.conn.publish(topic, payload, retain=c["retain"])   # Fehler -> run() verbindet neu
            with self._lock:
                self._last_sent[topic] = (payload, now)
            n += 1
        self.state["gesendet"] += n
        self.state["letzte_sendung"] = now


def parse_packets(buf):
    """Zerlegt den Empfangspuffer in vollständige MQTT-Pakete.
    Liefert (liste von (kopf_byte, rumpf), rest)."""
    out = []
    i = 0
    while True:
        if len(buf) - i < 2:
            break
        mult, length, j = 1, 0, i + 1
        ok = False
        for _ in range(4):
            if j >= len(buf):
                break
            b = buf[j]
            length += (b & 0x7F) * mult
            mult *= 128
            j += 1
            if not b & 0x80:
                ok = True
                break
        else:
            raise MqttError("Ungültige Paketlänge vom Broker")
        if not ok or len(buf) - j < length:
            break
        out.append((buf[i], buf[j:j + length]))
        i = j + length
    return out, buf[i:]


def parse_publish(head, body):
    """PUBLISH-Paket -> (topic, payload_bytes, qos, packet_id)."""
    qos = (head >> 1) & 0x03
    tl = struct.unpack(">H", body[:2])[0]
    topic = body[2:2 + tl].decode("utf-8", "replace")
    pos = 2 + tl
    pid = None
    if qos:
        pid = struct.unpack(">H", body[pos:pos + 2])[0]
        pos += 2
    return topic, body[pos:], qos, pid


def test_broker(host, port, user, password, client_id):
    conn = MqttConnection(host, port, client_id + "-test", user, password, timeout=5)
    try:
        conn.connect()
        conn.disconnect()
        return {"ok": True}
    except (OSError, MqttError) as e:
        return {"ok": False, "fehler": str(e) if isinstance(e, MqttError) else friendly(e).replace(" und Modbus TCP in der FusionSolar-App freigeben", " – läuft der Broker?")}
