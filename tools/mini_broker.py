"""Minimaler MQTT-3.1.1-Broker für Tests (nur Python-Standardbibliothek).

Kann: CONNECT, SUBSCRIBE (inkl. + und #), PUBLISH QoS 0/1 (weitergeleitet als QoS 0),
PINGREQ, DISCONNECT. Kein Retain, keine Anmeldung. Nicht für den echten Betrieb gedacht.

    python tools/mini_broker.py [port]
"""

import socket
import struct
import sys
import threading


def _read_len(sock):
    mult, val = 1, 0
    for _ in range(4):
        b = sock.recv(1)
        if not b:
            raise ConnectionError
        val += (b[0] & 0x7F) * mult
        if not b[0] & 0x80:
            return val
        mult *= 128
    raise ConnectionError


def _recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        part = sock.recv(n - len(buf))
        if not part:
            raise ConnectionError
        buf += part
    return buf


def _enc_len(n):
    out = b""
    while True:
        d = n % 128
        n //= 128
        out += bytes([d | (0x80 if n else 0)])
        if not n:
            return out


def topic_matches(flt, topic):
    f, t = flt.split("/"), topic.split("/")
    for i, part in enumerate(f):
        if part == "#":
            return True
        if i >= len(t) or (part != "+" and part != t[i]):
            return False
    return len(f) == len(t)


class MiniBroker:
    def __init__(self, port=0, host="127.0.0.1"):
        self.srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.srv.bind((host, port))
        self.srv.listen(16)
        self.port = self.srv.getsockname()[1]
        self.clients = {}          # sock -> set(filter)
        self.lock = threading.Lock()
        self.running = True

    def start(self):
        threading.Thread(target=self._accept, daemon=True).start()
        return self

    def stop(self):
        self.running = False
        try:
            self.srv.close()
        except OSError:
            pass
        with self.lock:
            for c in list(self.clients):
                try:
                    c.close()
                except OSError:
                    pass
            self.clients.clear()

    def _accept(self):
        while self.running:
            try:
                c, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._client, args=(c,), daemon=True).start()

    def _client(self, c):
        with self.lock:
            self.clients[c] = set()
        try:
            while self.running:
                head = _recv_exact(c, 1)[0]
                body = _recv_exact(c, _read_len(c))
                typ = head >> 4
                if typ == 1:                                   # CONNECT
                    c.sendall(b"\x20\x02\x00\x00")
                elif typ == 8:                                 # SUBSCRIBE
                    pid = body[:2]
                    i, codes = 2, b""
                    while i < len(body):
                        n = struct.unpack(">H", body[i:i + 2])[0]
                        flt = body[i + 2:i + 2 + n].decode("utf-8")
                        i += 3 + n
                        with self.lock:
                            self.clients[c].add(flt)
                        codes += b"\x00"
                    c.sendall(b"\x90" + _enc_len(2 + len(codes)) + pid + codes)
                elif typ == 3:                                 # PUBLISH
                    qos = (head >> 1) & 3
                    n = struct.unpack(">H", body[:2])[0]
                    topic = body[2:2 + n].decode("utf-8")
                    pos = 2 + n
                    if qos:
                        c.sendall(b"\x40\x02" + body[pos:pos + 2])
                        pos += 2
                    self.publish(topic, body[pos:])
                elif typ == 12:                                # PINGREQ
                    c.sendall(b"\xd0\x00")
                elif typ == 14:                                # DISCONNECT
                    break
        except (ConnectionError, OSError):
            pass
        finally:
            with self.lock:
                self.clients.pop(c, None)
            try:
                c.close()
            except OSError:
                pass

    def publish(self, topic, payload):
        if isinstance(payload, str):
            payload = payload.encode("utf-8")
        t = topic.encode("utf-8")
        body = struct.pack(">H", len(t)) + t + payload
        pkt = b"\x30" + _enc_len(len(body)) + body
        with self.lock:
            targets = [s for s, f in self.clients.items() if any(topic_matches(x, topic) for x in f)]
        for s in targets:
            try:
                s.sendall(pkt)
            except OSError:
                pass


if __name__ == "__main__":
    b = MiniBroker(int(sys.argv[1]) if len(sys.argv) > 1 else 1883, "0.0.0.0").start()
    print(f"Mini-Broker läuft auf Port {b.port} – Strg+C beendet")
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        b.stop()
