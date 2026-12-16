# Huawei-Wallbox-Dashboard-MK1 (Version 1.0.0)

Liest die Daten einer Huawei-Wallbox (SCharger-7KS / -22KT, auch auf 11 kW begrenzt), zeigt sie auf
einer Webseite im Netzwerk und sendet jeden Wert als einzelnes MQTT-Topic an einen Broker.
Die Wallbox wird **nicht gesteuert**.

![Übersicht](docs/screenshot.png)

> **Wichtig:** Huawei veröffentlicht die Wallbox-Schnittstelle nicht offen. Dieses Programm wurde nur
> gegen den mitgelieferten Simulator getestet, **nicht an einer echten Wallbox**. Welcher der Wege
> unten funktioniert, hängt von Anschlussart und Firmware ab.

## Start
1. `Huawei-Wallbox-Dashboard-MK1.exe` starten (Windows-Firewall: private Netzwerke erlauben).
2. `http://<IP-des-PCs>:8095/` öffnen, Reiter **Einstellungen**.
3. Einen der Wege einrichten.

Die IP der Wallbox steht in der Geräteliste des Routers. Dort eine feste Adresse vergeben.

## Weg 1: Modbus TCP
IP-Adresse eintragen, Profil „automatisch“, speichern.

| Anschlussart | IP eintragen | Stand |
|---|---|---|
| Anlage mit **EMMA / SmartHEMS** | IP der EMMA | von anderen Nutzern erprobte Register (30000er) |
| Wallbox direkt | IP der Wallbox | unsicher; manche Firmware hat Port 502 geschlossen |
| Nur SDongle, ohne EMMA | IP des Dongles | nicht bestätigt, dass er die Wallbox durchreicht |

In der FusionSolar-App muss Modbus TCP freigegeben sein. Der Dongle bzw. Wechselrichter bedient oft
nur **einen** Modbus-Client – ein anderes Programm (z. B. ein Solar-Dashboard) kann sonst gestört werden.

## Weg 2: OCPP 1.6 (wenn Modbus nichts liefert)
Die Wallbox verbindet sich selbst mit dem Programm.

1. Im Programm **OCPP-Empfang aktiv** setzen, Port 8887, IP der Wallbox unter „Nur diese IP zulassen“.
2. In der Wallbox (Installateur-Zugang in der FusionSolar-App bzw. Weboberfläche) als OCPP-Server
   `ws://<IP-des-PCs>:8887/` eintragen, ohne TLS. Menüpunkte unterscheiden sich je nach Firmware.
3. Vorher den bisherigen Eintrag notieren, damit er sich wiederherstellen lässt.

Zu beachten:
- Eine eventuell schon eingetragene OCPP-Gegenstelle (Abrechnungsdienst, evcc) wird dabei ersetzt.
- **Ladungen/Karten freigeben** (an): Fragt die Wallbox hier nach, wird **jede** Karte akzeptiert.
  Ausgeschaltet werden solche Anfragen abgelehnt.
- **Messwert-Versand einstellen** (an): Das Programm setzt in der Wallbox `MeterValuesSampledData`
  und `MeterValueSampleInterval`. Das ist die einzige Einstellung, die es dort ändert.
- Die Verbindung ist unverschlüsselt und nur für das Heimnetz gedacht.

## Diagnose
Reiter **Diagnose → Diagnosebericht erstellen** fragt alle bekannten Register ab (nur lesend) und
speichert eine Textdatei. Damit lassen sich Register und Profil an die eigene Wallbox anpassen.

## MQTT
Topics: `<basis>/<gruppe>/<wert>`, Basis standardmäßig `huawei_wallbox`, dazu `<basis>/status`
(`online`/`offline`). Beispiele:

```
huawei_wallbox/laden/leistung_kw      10.9
huawei_wallbox/laden/status           Lädt
huawei_wallbox/laden/strom_l1         15.7
huawei_wallbox/energie/energie_sitzung_kwh  4.2
```

Ja/Nein-Werte werden als `1`/`0` gesendet. Die vollständige Liste steht im Reiter **Werte**; dort ist
für jeden Wert einstellbar, ob er gesendet wird. Veraltete Werte werden nicht erneut gesendet.

## exe bauen
- **GitHub:** Inhalt der ZIP ins Repository hochladen (inklusive des versteckten Ordners `.github`,
  auf dem Mac im Finder mit ⌘⇧. sichtbar). Unter *Actions* entsteht das Paket, unter *Releases* die Version.
- **Offline:** siehe `offline_build_kit/ANLEITUNG.md`.

## Testen ohne Wallbox
```
python tools/wallbox_simulator.py                       # Modbus, Port 15021
python tools/wallbox_simulator.py --ocpp 127.0.0.1:8887 # OCPP-Wallbox
python -m unittest discover -s tests
```

## Linux / Raspberry Pi / OpenWrt
`python3 app.py` genügt (nur Standardbibliothek). Dienst-Dateien: `tools/linux`, `tools/openwrt`.
