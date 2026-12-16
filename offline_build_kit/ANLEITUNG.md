# Huawei-Wallbox-Dashboard-MK1 – Windows-exe offline bauen: Mac lädt, Win10 baut

**Offline-Build-Kit v1.0.0**

Drei Skripte, drei Schritte. Python 3.11 (64-Bit) muss auf dem Windows-10-PC
bereits installiert sein. Das Kit lädt auf dem Mac PyInstaller herunter,
installiert es auf dem Windows-PC ohne Internet und baut dort die exe. Das
Ergebnis entspricht dem GitHub-Actions-Build (gleiche PyInstaller-Version
6.22.3, gleiche Optionen, gleicher Paketinhalt).

Das Dashboard selbst braucht nur die Python-Standardbibliothek – deshalb
lädt das Kit nur PyInstaller und dessen Abhängigkeiten.

```
Huawei-Wallbox-Dashboard-MK1/
├── app.py, wallbox/, icon.ico, tools/, tests/   <- wird gebaut
└── offline_build_kit/
    ├── 1_mac_pakete_herunterladen.sh       <- läuft auf dem Mac (mit Internet)
    ├── 2_win10_pakete_installieren.bat     <- läuft auf dem Win10-PC
    ├── 3_win10_exe_bauen.bat               <- läuft auf dem Win10-PC
    ├── _pruefsummen.py                     <- Hilfsskript für Schritt 2
    └── ANLEITUNG.md                        <- diese Datei
```

---

## Schritt 1 – auf dem Mac

1. Das Projekt (Repo-Ordner oder entpackte ZIP) auf den Mac holen.
2. Terminal öffnen, in den Kit-Ordner wechseln und das Skript starten:
   ```bash
   cd ~/Downloads/Huawei-Wallbox-Dashboard-MK1/offline_build_kit
   chmod +x 1_mac_pakete_herunterladen.sh
   ./1_mac_pakete_herunterladen.sh
   ```
3. Es entstehen
   - der Ordner **`offline_pakete`** mit den `.whl`-Dateien für `pyinstaller`
     (6.22.3) samt `pefile`, `pywin32-ctypes`, `altgraph`,
     `pyinstaller-hooks-contrib`, `packaging` und `setuptools` – passend für
     **Windows 64-Bit / Python 3.11**, egal welches Python auf dem Mac läuft
     (auf dem Mac wird nichts installiert),
   - die Prüfsummen-Datei `offline_pakete/SHA256SUMS.txt`,
   - die Datei **`paketliste.txt`**.
4. Den **kompletten Projektordner** (mit `app.py`, `wallbox`, `icon.ico` und
   `offline_build_kit`) auf den Windows-PC kopieren, z. B. per USB-Stick.

## Schritt 2 – auf dem Windows-10-PC

Im Ordner `offline_build_kit` doppelt auf **`2_win10_pakete_installieren.bat`** klicken.

- Sucht ein passendes Python 3.11 (64-Bit) – erst `python`, dann `py -3.11`.
- Prüft alle Pakete gegen die Prüfsummen.
- Legt die virtuelle Umgebung `venv` an und installiert PyInstaller
  **ohne Internet** aus `offline_pakete`.

Nur einmal nötig. Bei späteren Programmversionen direkt mit Schritt 3 weitermachen.

## Schritt 3 – auf dem Windows-10-PC

Doppelklick auf **`3_win10_exe_bauen.bat`**.

- **Quelle:** Liegt im Kit-Ordner **eine** Projekt-ZIP (z. B. „Source code (zip)“
  eines GitHub-Releases), wird diese entpackt und gebaut. Sonst nimmt das Kit
  den Projektordner, in dem es liegt (`..\app.py`).
- Liest die Version aus `APP_VERSION = "…"` in `app.py`.
- Führt die Tests aus (nur Standardbibliothek, lokaler Simulator).
- Baut wie der GitHub-Workflow (`--onefile --console`, Symbol `icon.ico`).
- Ergebnis – derselbe Inhalt wie das Release-Paket auf GitHub:
  ```
  fertige_exe\Huawei-Wallbox-Dashboard-MK1-v<Version>-windows\
      Huawei-Wallbox-Dashboard-MK1.exe
      README.md
      config.beispiel.json
      CHANGELOG.md
      docs\*.png
      daten\LIESMICH.txt
      tools\wallbox_simulator.py
  fertige_exe\Huawei-Wallbox-Dashboard-MK1-v<Version>-windows.zip
  ```

Neue Programmversion bauen: neuen Quellcode in den Projektordner kopieren
(oder neue Projekt-ZIP in den Kit-Ordner legen) und Schritt 3 erneut starten.

---

## exe benutzen

1. Den Ordner `Huawei-Wallbox-Dashboard-MK1-v<Version>-windows` an den gewünschten
   Platz kopieren und `Huawei-Wallbox-Dashboard-MK1.exe` starten.
2. Daneben entstehen `config.json` und der Ordner `daten`.
3. Das Konsolenfenster zeigt die Adresse an: `http://<Rechner-IP>:8095/`.
   Beim ersten Start fragt Windows ggf. nach der Firewall-Freigabe:
   „Private Netzwerke“ erlauben.
4. Weiter geht es mit der Einrichtung laut `README.md` (Wallbox-Adresse
   bzw. OCPP, MQTT).

---

## Fehlerbehebung

- **„Kein passendes Python 3.11 (64-Bit) gefunden“** (Schritt 2) →
  `python --version` bzw. `py --list` prüfen. Die Pakete aus Schritt 1 passen
  nur zu 3.11 / 64-Bit. Anderes Python? Dann im Mac-Skript oben
  `PY_VER="3.11"` anpassen (z. B. `"3.12"`) und Schritt 1 wiederholen.
- **„DEFEKT“/„FEHLT“ bei der Paketprüfung** → Kopiervorgang unvollständig;
  `offline_pakete` erneut auf den PC kopieren.
- **„venv mit PyInstaller wurde nicht gefunden“** (Schritt 3) → erst Schritt 2
  erfolgreich durchlaufen lassen, im selben Ordner.
- **„Quellcode nicht gefunden“** → `offline_build_kit` muss im Projektordner
  neben `app.py` liegen – oder eine Projekt-ZIP im Kit-Ordner.
- **„mehrere ZIP-Dateien“** → nur eine Projekt-ZIP in den Kit-Ordner legen.
- **„Tests fehlgeschlagen“** → der Quellcode ist unvollständig oder beschädigt;
  Projektordner bzw. ZIP neu kopieren.
- **Windows Defender meldet die neue exe** → normal bei frisch gebauten,
  unsignierten PyInstaller-Dateien: „Trotzdem ausführen“ bzw. Ausnahme eintragen.
- **Port 8095 belegt** → in `config.json` unter `"web"` → `"port"` einen
  freien Port eintragen.

## Änderungen

- **v1.0.0** – erste Version für Huawei-Wallbox-Dashboard-MK1 1.0.0
  (PyInstaller 6.22.3, Python 3.11, Paket wie GitHub-Release).
