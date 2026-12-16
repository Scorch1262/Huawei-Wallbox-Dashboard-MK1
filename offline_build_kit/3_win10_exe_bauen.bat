@echo off
REM ============================================================
REM  Huawei-Wallbox-Dashboard-MK1 Offline-Build-Kit v1.0.0
REM  Schritt 3 von 3 - auf dem Windows-10-PC ausfuehren.
REM
REM  Baut aus dem Quellcode die exe - genauso wie der
REM  GitHub-Actions-Workflow (--onefile --console, eigenes Symbol)
REM  und stellt dasselbe Paket zusammen wie das GitHub-Release:
REM    fertige_exe\Huawei-Wallbox-Dashboard-MK1-v<Version>-windows\
REM    fertige_exe\Huawei-Wallbox-Dashboard-MK1-v<Version>-windows.zip
REM
REM  Quelle: eine Projekt-ZIP neben diesen Skripten (z. B. "Source
REM  code (zip)" eines Releases) - oder, falls keine ZIP daliegt,
REM  der Projektordner, in dem dieses Kit liegt.
REM ============================================================

setlocal EnableDelayedExpansion
cd /d "%~dp0"
set "KITDIR=%~dp0"
set "APPNAME=Huawei-Wallbox-Dashboard-MK1"

echo.
echo === %APPNAME% Offline-Build-Kit v1.0.0 ===
echo === Schritt 3: exe bauen ===
echo.

if not exist "venv\Scripts\pyinstaller.exe" (
    echo [FEHLER] venv mit PyInstaller wurde nicht gefunden.
    echo Bitte zuerst "2_win10_pakete_installieren.bat" ausfuehren.
    pause
    exit /b 1
)

REM --- Quelle suchen: 1) Projekt-ZIP im Kit-Ordner  2) Projektordner eine Ebene hoeher ---
set "APPDIR="
set "ZIPANZ=0"
set "ZIPDATEI="
for %%Z in ("%KITDIR%*.zip") do (
    set /a ZIPANZ+=1
    set "ZIPDATEI=%%~fZ"
)
if !ZIPANZ! GTR 1 (
    echo [FEHLER] Im Kit-Ordner liegen mehrere ZIP-Dateien - bitte nur eine Projekt-ZIP hineinlegen.
    pause
    exit /b 1
)
if !ZIPANZ! EQU 1 (
    echo Entpacke !ZIPDATEI! ...
    if exist "projekt" rmdir /s /q "projekt"
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Expand-Archive -LiteralPath $env:ZIPDATEI -DestinationPath 'projekt' -Force"
    if errorlevel 1 (
        echo [FEHLER] ZIP konnte nicht entpackt werden.
        pause
        exit /b 1
    )
    for /r "projekt" %%F in (app.py) do (
        if exist "%%F" (
            findstr /m /c:"%APPNAME%" "%%F" >nul 2>nul
            if not errorlevel 1 if not defined APPDIR set "APPDIR=%%~dpF"
        )
    )
    if not defined APPDIR (
        echo [FEHLER] In der ZIP wurde keine app.py von %APPNAME% gefunden.
        pause
        exit /b 1
    )
)
if not defined APPDIR if exist "%KITDIR%..\app.py" set "APPDIR=%KITDIR%..\"
if not defined APPDIR (
    echo [FEHLER] Quellcode nicht gefunden.
    echo Entweder liegt dieser Ordner offline_build_kit im Projektordner
    echo ^(neben app.py^) - oder eine Projekt-ZIP liegt hier im Kit-Ordner.
    pause
    exit /b 1
)
for %%I in ("!APPDIR!.") do set "APPDIR=%%~fI\"
for %%N in (app.py wallbox\abfrage.py wallbox\webui.py icon.ico) do (
    if not exist "!APPDIR!%%N" (
        echo [FEHLER] Datei fehlt: !APPDIR!%%N
        pause
        exit /b 1
    )
)
echo Quelle: !APPDIR!

REM --- Version aus APP_VERSION = "x.y.z" lesen (Pfad per Umgebungsvariable) ---
set "APPVER="
set "HWD_APPPY=!APPDIR!app.py"
for /f "usebackq delims=" %%V in (`venv\Scripts\python.exe -c "import re,os;m=re.search(r'^APP_VERSION\s*=\s*[\x22\x27]([0-9A-Za-z.\-]+)',open(os.environ['HWD_APPPY'],encoding='utf-8').read(),re.M);print(m.group(1) if m else '')"`) do set "APPVER=%%V"
if not defined APPVER (
    echo [FEHLER] Version in app.py nicht gefunden.
    pause
    exit /b 1
)
echo Version: !APPVER!

REM --- Schnelltest des Quellcodes (nur Standardbibliothek, lokaler Simulator) ---
if exist "!APPDIR!tests\test_alles.py" (
    echo.
    echo Pruefe den Quellcode ^(Tests^) ...
    pushd "!APPDIR!"
    "!KITDIR!venv\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py"
    set "TESTERR=!errorlevel!"
    popd
    if not "!TESTERR!"=="0" (
        echo [FEHLER] Tests fehlgeschlagen - Build abgebrochen.
        pause
        exit /b 1
    )
)

set "PKG=%APPNAME%-v!APPVER!-windows"
if not exist "fertige_exe" mkdir "fertige_exe"
if exist "build_tmp" rmdir /s /q "build_tmp"

echo.
echo Baue %APPNAME%.exe ... ^(dauert ca. 1 Minute^)
echo.
pushd "!APPDIR!"
"!KITDIR!venv\Scripts\pyinstaller.exe" --noconfirm --clean --onefile --console ^
    --name "%APPNAME%" --icon "!APPDIR!icon.ico" ^
    --paths "!APPDIR!." --collect-submodules wallbox ^
    --distpath "!KITDIR!build_tmp\dist" --workpath "!KITDIR!build_tmp\work" ^
    --specpath "!KITDIR!build_tmp" "!APPDIR!app.py"
set "PYIERR=!errorlevel!"
popd
if not "!PYIERR!"=="0" (
    echo [FEHLER] Build fehlgeschlagen - siehe Meldungen oben.
    pause
    exit /b 1
)
if not exist "build_tmp\dist\%APPNAME%.exe" (
    echo [FEHLER] PyInstaller lief durch, aber die exe fehlt.
    pause
    exit /b 1
)

REM --- Paket wie beim GitHub-Release zusammenstellen ---
if exist "fertige_exe\!PKG!" rmdir /s /q "fertige_exe\!PKG!"
if exist "fertige_exe\!PKG!.zip" del /q "fertige_exe\!PKG!.zip"
mkdir "fertige_exe\!PKG!\daten"
mkdir "fertige_exe\!PKG!\tools"
mkdir "fertige_exe\!PKG!\docs"
move /y "build_tmp\dist\%APPNAME%.exe" "fertige_exe\!PKG!\%APPNAME%.exe" >nul
copy /y "!APPDIR!README.md" "fertige_exe\!PKG!\" >nul
copy /y "!APPDIR!CHANGELOG.md" "fertige_exe\!PKG!\" >nul
copy /y "!APPDIR!docs\*.png" "fertige_exe\!PKG!\docs\" >nul
copy /y "!APPDIR!config.beispiel.json" "fertige_exe\!PKG!\" >nul
copy /y "!APPDIR!tools\wallbox_simulator.py" "fertige_exe\!PKG!\tools\" >nul
(
    echo Hier legt das Programm seine Daten ab:
    echo - verlauf.json  Leistungsverlauf und Tageszaehler
) > "fertige_exe\!PKG!\daten\LIESMICH.txt"

REM Kurztest der exe
"fertige_exe\!PKG!\%APPNAME%.exe" --version
if errorlevel 1 (
    echo [WARNUNG] Kurztest der exe ^(--version^) fehlgeschlagen.
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "Compress-Archive -Path 'fertige_exe\!PKG!' -DestinationPath 'fertige_exe\!PKG!.zip' -Force"

REM Aufraeumen der Zwischendateien
if exist "build_tmp" rmdir /s /q "build_tmp"
if exist "projekt" rmdir /s /q "projekt"

echo.
echo ============================================================
echo  FERTIG
echo.
echo  Im Ordner
echo    %~dp0fertige_exe
echo  liegt jetzt:
dir /b "fertige_exe"
echo.
echo  Den Ordner !PKG! an den gewuenschten Platz kopieren und
echo  %APPNAME%.exe starten. Daneben entstehen config.json und
echo  der Ordner daten. Das Konsolenfenster zeigt die Adresse der
echo  Webseite ^(Standard-Port 8095, in der Windows-Firewall fuer
echo  private Netzwerke freigeben^).
echo ============================================================
echo.
pause
