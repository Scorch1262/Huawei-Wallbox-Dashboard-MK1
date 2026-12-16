"""Modbus-Abfrage: erkennt Profil und Unit-IDs selbst und liest die Werte (nur lesend)."""

from . import register as reg
from .modbus import ModbusError, ModbusException, ModbusTcpClient, ModbusTimeout, friendly

SCAN_UNITS = [1, 0, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]
# Antwort "gibt es nicht" -> Register merken und nicht mehr abfragen
PERMANENT = (1, 2, 3)


def make_client(cfg, unit=1, timeout=None, delay=1.0):
    return ModbusTcpClient(cfg["host"], cfg["port"], unit, timeout or cfg["timeout_s"],
                           connect_delay=delay, max_timeouts=3)


def _probe(client, unit, addr, count):
    """True, wenn die Unit dieses Register beantwortet. Verbindungsfehler werden weitergereicht."""
    client.unit = unit
    if not client.connected:
        client.connect()
    try:
        client.read_holding(addr, count, retries=0)
        return True
    except (ModbusException, ModbusTimeout):
        return False


def units_from_device_list(client, log):
    """EMMA/SmartHEMS liefert die Unit-IDs selbst. Andere Geräte beantworten das nicht."""
    station = stecker = None
    for unit in (0, 100):
        client.unit = unit
        try:
            if not client.connected:
                client.connect()
            devices = client.read_device_list()
        except (ModbusException, ModbusTimeout):
            continue
        except ModbusError:
            client.close()
            continue
        for a in devices:
            text = " ".join(a.values()).upper()
            sid = a.get(5, "")
            if not sid.isdigit():
                continue
            if "SMARTACGUN" in text:
                stecker = stecker if stecker is not None else int(sid)
            elif "CHARGER" in text or "SCHARGER" in text:
                station = station if station is not None else int(sid)
        if station is not None or stecker is not None:
            log(f"Geräteliste (Unit {unit}): Ladestation {station}, Anschluss {stecker}")
            break
    return station, stecker


def detect(cfg, log):
    """-> {"profil": "smarthems"|"direkt", "station": unit|None, "stecker": unit|None} oder None."""
    profil = cfg["profil"]
    if profil == "direkt":
        return {"profil": "direkt", "station": cfg["unit_station"] if cfg["unit_station"] >= 0 else 1, "stecker": None}
    client = make_client(cfg, timeout=min(cfg["timeout_s"], 4), delay=0.5)
    try:
        client.connect()                               # Fehler hier = Gerät nicht erreichbar
        st = cfg["unit_station"] if cfg["unit_station"] >= 0 else None
        gun = cfg["unit_stecker"] if cfg["unit_stecker"] >= 0 else None
        if st is None and gun is None:
            st, gun = units_from_device_list(client, log)
        silent = 0
        if st is None and gun is None:
            for u in SCAN_UNITS:
                try:
                    if st is None and _probe(client, u, 30500, 2):
                        st = u
                    if gun is None and _probe(client, u, 31006, 2):
                        gun = u
                except ModbusError:
                    silent += 1
                    client.close()
                    if silent >= 3:
                        break
                if st is not None and gun is not None:
                    break
        if profil == "auto" and st is not None and gun is None:
            # von Hand eingetragene Unit: prüfen, ob dort nur der "direkt"-Block antwortet
            if not _probe(client, st, 30500, 2) and _probe(client, st, 4096, 2):
                return {"profil": "direkt", "station": st, "stecker": None}
        if st is not None or gun is not None:
            return {"profil": "smarthems", "station": st, "stecker": gun}
        if profil == "auto":
            for u in SCAN_UNITS[:4]:
                try:
                    if _probe(client, u, 4096, 2):
                        return {"profil": "direkt", "station": u, "stecker": None}
                except ModbusError:
                    client.close()
        return None
    finally:
        client.close()


class Reader:
    def __init__(self, cfg, found, log):
        self.found, self.log = found, log
        self.client = make_client(cfg)
        self.unsupported = set()                        # (unit, adresse)

    def close(self):
        self.client.close()

    def _plan(self):
        f = self.found
        if f["profil"] == "direkt":
            return [(f["station"], reg.DIREKT)]
        plan = []
        if f["station"] is not None:
            plan.append((f["station"], reg.STATION))
        if f["stecker"] is not None:
            plan.append((f["stecker"], reg.STECKER))
        return plan

    def _read(self, unit, regs, values):
        """Block lesen; lehnt das Gerät ihn ab, jedes Register einzeln versuchen."""
        start, end = regs[0].addr, regs[-1].addr + regs[-1].words
        self.client.unit = unit
        try:
            data = self.client.read_holding(start, end - start)
        except ModbusException as e:
            if len(regs) > 1:
                for r in regs:
                    self._read(unit, [r], values)
            elif e.code in PERMANENT:
                self.unsupported.add((unit, start))
            return
        for r in regs:
            off = r.addr - start
            v = r.decode(data[off:off + r.words])
            if v is not None:
                values[r.key] = v

    def poll(self):
        if not self.client.connected:
            self.client.connect()
        values, timeouts = {}, 0
        for unit, regs in self._plan():
            usable = [r for r in regs if (unit, r.addr) not in self.unsupported]
            for block in reg.blocks(usable):
                try:
                    self._read(unit, block, values)
                except ModbusTimeout:
                    timeouts += 1
                    if timeouts >= 2:
                        raise
        if not values:
            raise ModbusError("Keine Werte erhalten – Unit-ID/Profil unter Einstellungen prüfen")
        return values


def report(cfg, log):
    """Diagnosebericht: welche Unit antwortet auf welches bekannte Register?"""
    lines = [f"Diagnose {cfg['host']}:{cfg['port']}", ""]
    client = make_client(cfg, timeout=3, delay=0.5)
    every = reg.STATION + reg.STECKER + reg.DIREKT
    try:
        client.connect()
        for unit in (0, 100):
            client.unit = unit
            try:
                if not client.connected:
                    client.connect()
                for d in client.read_device_list():
                    lines.append(f"Geräteliste (Unit {unit}): {d}")
            except ModbusError as e:
                lines.append(f"Geräteliste Unit {unit}: {friendly(e)}")
        silent = 0
        for unit in SCAN_UNITS + [100]:
            try:
                hits = [a for a in (4096, 30000, 30078, 30500, 31006) if _probe(client, unit, a, 2)]
            except ModbusError as e:
                lines.append(f"Unit {unit}: {friendly(e)}")
                client.close()
                silent += 1
                if silent >= 4:
                    lines.append("Abbruch: keine Antworten.")
                    break
                continue
            if not hits:
                lines.append(f"Unit {unit}: keine bekannten Register")
                continue
            lines.append(f"Unit {unit}: antwortet auf {hits}")
            for r in every:
                try:
                    client.unit = unit
                    if not client.connected:
                        client.connect()
                    raw = client.read_holding(r.addr, r.words, retries=0)
                    lines.append(f"   {r.addr:5d} {r.key:24s} = {r.decode(raw)!s:28s} roh {raw[:4]}")
                except ModbusException as e:
                    lines.append(f"   {r.addr:5d} {r.key:24s} - Ausnahme {e.code}")
                except ModbusError as e:
                    lines.append(f"   {r.addr:5d} {r.key:24s} - {friendly(e)}")
                    client.close()
                    break
    except (OSError, ModbusError) as e:
        lines.append(f"Keine Verbindung: {friendly(e)}")
    finally:
        client.close()
    log("Diagnosebericht erstellt")
    return "\n".join(lines) + "\n"
