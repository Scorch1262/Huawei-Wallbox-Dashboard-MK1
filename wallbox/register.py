"""Werte-Katalog und Registerprofile der Huawei-Wallbox (SCharger-7KS / -22KT, auch auf 11 kW begrenzt).

Huawei veröffentlicht diese Register nicht offen. Quellen:
  "smarthems": huawei-solar-lib (wlcrs), an Wallboxen hinter einer EMMA erprobt
  "direkt":    Adressblock 0x1000 (ioBroker.sun2000 / evcc-Forum), NICHT bestätigt
"""

# Schlüssel -> (Name, Einheit, Gruppe).  Der Schlüssel ist zugleich das MQTT-Topic: <basis>/<gruppe>/<schlüssel>
KATALOG = {}


def _k(gruppe, *eintraege):
    for key, name, unit in eintraege:
        KATALOG[key] = (name, unit, gruppe)


_k("laden",
   ("status", "Status", ""), ("status_code", "Status (Code)", ""), ("laedt", "Lädt", ""),
   ("fahrzeug_verbunden", "Fahrzeug verbunden", ""), ("leistung_kw", "Ladeleistung", "kW"),
   ("strom_l1", "Strom L1", "A"), ("strom_l2", "Strom L2", "A"), ("strom_l3", "Strom L3", "A"),
   ("spannung_l1", "Spannung L1", "V"), ("spannung_l2", "Spannung L2", "V"), ("spannung_l3", "Spannung L3", "V"),
   ("wartegrund", "Wartegrund", ""), ("lademodus_aktiv", "Aktiver Lademodus", ""), ("ladeart", "Ladeart", ""),
   ("pwm_prozent", "PWM-Tastverhältnis", "%"), ("kabel_max_a", "Kabel max. Strom", "A"),
   ("angebotener_strom_a", "Angebotener Strom", "A"), ("fahrzeug_soc", "Ladestand Fahrzeug", "%"))
_k("energie",
   ("energie_gesamt_kwh", "Zähler gesamt", "kWh"), ("energie_sitzung_kwh", "Diese Ladung", "kWh"),
   ("energie_heute_kwh", "Heute (berechnet)", "kWh"), ("ziel_energie_kwh", "Ziel-Energie", "kWh"))
_k("stecker",
   ("relais", "Schütz/Relais", ""), ("verriegelung", "Steckerverriegelung", ""),
   ("temperatur_stecker", "Temperatur Anschluss", "°C"), ("stecker_leistung_kw", "Nennleistung Anschluss", "kW"),
   ("energie_stecker_kwh", "Zähler Anschluss", "kWh"))
_k("geraet",
   ("modell", "Modell", ""), ("seriennummer", "Seriennummer", ""), ("software", "Software", ""),
   ("hardware", "Hardware", ""), ("nennleistung_kw", "Nennleistung", "kW"), ("temperatur", "Temperatur Gehäuse", "°C"),
   ("netz_spannung_l1", "Eingang L1", "V"), ("netz_spannung_l2", "Eingang L2", "V"), ("netz_spannung_l3", "Eingang L3", "V"),
   ("wlan_dbm", "WLAN-Signal", "dBm"), ("zaehler_verbunden", "Externer Zähler", ""),
   ("bluetooth_name", "Bluetooth-Name", ""), ("led", "LED-Ring", ""))
_k("einstellungen",
   ("max_ladeleistung_kw", "Max. Ladeleistung", "kW"), ("min_ladeleistung_kw", "Min. Ladeleistung", "kW"),
   ("dynamische_grenze_kw", "Dynamische Leistungsgrenze", "kW"), ("hauptsicherung_a", "Hauptsicherung", "A"),
   ("phasenbetrieb", "Schützbetrieb", ""), ("arbeitsmodus", "Arbeitsmodus", ""), ("max_strom_a", "Max. Ladestrom", "A"),
   ("verriegelungsmodus", "Verriegelungsmodus", ""), ("max_netzbezug_kw", "Max. Leistung aus Netz", "kW"),
   ("ueberschuss_start_kw", "Überschuss-Startschwelle", "kW"))

JA_NEIN = {0: "nein", 1: "ja"}
STATUS = {0: "Bereit", 1: "Fahrzeug angesteckt", 2: "Wartet (Zeitplan)", 3: "Lädt", 4: "Ladung beendet",
          5: "Störung", 6: "Wartet (Lastmanagement)", 7: "Firmware-Update", 8: "Ladung startet", 9: "Alarm",
          10: "Wartet auf Solarstrom", 11: "Lädt mit Solarstrom"}
WARTEGRUND = {0: "-", 1: "Wartet auf Fahrzeug", 2: "Hausverbrauch zu hoch", 3: "Zu wenig Solarstrom",
              4: "Phasenumschaltung"}
LED = {0: "Bereit", 1: "Wartet auf Freigabe", 2: "Zeitplan", 3: "Lädt", 4: "Fertig", 5: "Lädt mit Solarstrom",
       6: "Störung", 7: "Update"}


class R:
    def __init__(self, key, addr, typ="u32", gain=1, enum=None, words=None):
        self.key, self.addr, self.typ, self.gain, self.enum = key, addr, typ, gain, enum
        self.words = words or 2

    def decode(self, regs):
        if self.typ == "str":
            raw = b"".join(w.to_bytes(2, "big") for w in regs)
            return raw.split(b"\0")[0].decode("utf-8", "replace").strip() or None
        v = (regs[0] << 16) | regs[1]
        if v == 0xFFFFFFFF or (self.typ == "i32" and v == 0x7FFFFFFF):
            return None                                     # "kein Wert"
        if self.typ == "i32" and v & 0x80000000:
            v -= 1 << 32
        if self.enum is not None:
            return self.enum.get(v, f"Code {v}")
        return v / self.gain if self.gain != 1 else v


# Profil "smarthems": Gerät (Ladestation)
STATION = [
    R("seriennummer", 30015, "str", words=16), R("software", 30031, "str", words=16),
    R("hardware", 30058, "str", words=16), R("nennleistung_kw", 30076, gain=10), R("modell", 30078, "str", words=14),
    R("bluetooth_name", 30094, "str", words=16),
    R("netz_spannung_l1", 30500, gain=10), R("netz_spannung_l2", 30502, gain=10), R("netz_spannung_l3", 30504, gain=10),
    R("energie_gesamt_kwh", 30506, gain=1000), R("temperatur", 30508, "i32", 10),
    R("min_ladeleistung_kw", 30510, gain=10), R("max_ladeleistung_kw", 30512, gain=10), R("wlan_dbm", 30514, "i32"),
    R("wartegrund", 30516, enum=WARTEGRUND), R("zaehler_verbunden", 30518, enum=JA_NEIN),
    R("dynamische_grenze_kw", 40000, gain=10), R("hauptsicherung_a", 40004),
    R("phasenbetrieb", 40032, enum={0: "1-phasig", 1: "3-phasig"}), R("led", 40038, enum=LED),
]
# Profil "smarthems": Ladeanschluss (eigene Unit-ID)
STECKER = [
    R("stecker_leistung_kw", 31004, gain=10), R("status_code", 31006),
    R("relais", 31008), R("temperatur_stecker", 31010, "i32", 10),
    R("spannung_l1", 31012, gain=10), R("spannung_l2", 31014, gain=10), R("spannung_l3", 31016, gain=10),
    R("strom_l1", 31018, gain=10), R("strom_l2", 31020, gain=10), R("strom_l3", 31022, gain=10),
    R("leistung_kw", 31024, gain=10), R("energie_stecker_kwh", 31026, gain=1000), R("pwm_prozent", 31028),
    R("verriegelung", 31030, enum={0: "verriegelt", 1: "entriegelt"}), R("kabel_max_a", 31032),
    R("lademodus_aktiv", 31034), R("ziel_energie_kwh", 31038, gain=10),
    R("ladeart", 31040, enum={0: "Sofort", 1: "Zeitplan", 2: "Nächste Fahrt"}),
    R("arbeitsmodus", 41000, enum={0: "Schnellladen", 1: "Solarstrom bevorzugt"}), R("max_strom_a", 41002, gain=10),
    R("verriegelungsmodus", 41006, enum={0: "immer verriegelt", 1: "beim Laden", 2: "wenn angesteckt"}),
    R("max_netzbezug_kw", 41008, gain=10), R("ueberschuss_start_kw", 41010, gain=10),
]
# Profil "direkt": Sammelblock der Wallbox selbst (unbestätigt)
DIREKT = [
    R("spannung_l1", 4096, gain=10), R("spannung_l2", 4098, gain=10), R("spannung_l3", 4100, gain=10),
    R("strom_l1", 4102, gain=10), R("strom_l2", 4104, gain=10), R("strom_l3", 4106, gain=10),
    R("leistung_kw", 4108, gain=10), R("status_code", 4110),
]


def blocks(regs, max_gap=8, max_len=60):
    """Benachbarte Register zu Leseblöcken zusammenfassen."""
    out = []
    for r in sorted(regs, key=lambda r: r.addr):
        if out:
            start = out[-1][0].addr
            end = out[-1][-1].addr + out[-1][-1].words
            if r.addr - end <= max_gap and r.addr + r.words - start <= max_len:
                out[-1].append(r)
                continue
        out.append([r])
    return out
