# AI Suite 1.5.5 für Windows x64 bauen

Dieser private Quellstand enthält die unveröffentlichten Änderungen für die SharedSetup-v3-Laufzeitprüfung. Der App-Ordner lässt sich unabhängig vom Installer erstellen. Das vorhandene Werkzeug zum Verpacken eines Installers ist auf **SharedSetup v2** festgelegt. Die App-Version ist in beiden Fällen **1.5.5**. Für eine Veröffentlichung mit geändertem Inhalt muss eine neue App-Version vergeben werden.

## Voraussetzungen

- Windows x64, PowerShell und ein kurzer, lokaler Arbeitsordner. Die ZIP vollständig entpacken und im Ordner mit dieser Datei arbeiten. Lange Pfade für Python und Windows aktivieren. Mehrere GB freier Speicher werden für die temporären Abhängigkeiten empfohlen.
- Reguläres CPython 3.14.11 x64 mit GIL. Kein Free-Threaded-Build. Der Befehl `python` muss diesen Interpreter aufrufen. Ohne `-O` bauen. Den experimentellen JIT für die Tests aktivieren.
- Go für amd64 im PATH, getestet mit Go 1.27.5. Alternativ `SUITE_GO` auf den vollständigen Pfad der Go-EXE setzen. Die beiden Starter benötigen nur die Go-Standardbibliothek.
- Für den normalen Build wird `uv` im PATH benötigt, Referenzversion 0.14.0. Der Build entpackt die für Windows gesperrten Python-Abhängigkeiten in ein temporäres Ziel mit `uv pip install --target`. Dabei werden nur Binärpakete mit passenden Hashes aus `app/requirements.lock` akzeptiert. Dafür sind ein passender Paketindex oder ein vollständig gefüllter uv-Cache erforderlich. Kein globaler Python-Paketimport in die App.
- Das offizielle **Windows embeddable package (64-bit)** für Python 3.14.11 separat als `inputs/python-3.14.11-embed-amd64.zip` bereitstellen. Erwartetes SHA-256 `52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964`. Die ZIP enthält weder diese Laufzeit noch Python-Wheels.

## Windows-Build bis zum fertigen App-Ordner

Diese Befehle in PowerShell im entpackten Quellordner ausführen. Das Ziel muss neu sein. Bei einem Fehler bleiben vorhandene App-Ordner erhalten.

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHON_JIT = '1'
$env:PYTHONUTF8 = '1'
python -B .\app\scripts\runtime_check.py
if ($LASTEXITCODE -ne 0) { throw 'Python runtime check failed' }
python -B .\windows\stage_app.py .\out\windows-x64\AI-Suite --embedded .\inputs\python-3.14.11-embed-amd64.zip
if ($LASTEXITCODE -ne 0) { throw 'Windows build failed' }
```

Der **fertige App-Ordner vor der Installer-Erstellung** ist `out\windows-x64\AI-Suite\`. Er enthält `AI-Suite.exe` für die Oberfläche, `AI-Suite-CLI.exe` für CLI und MCP, die gebündelte Laufzeit unter `.suite-runtime-31411`, die UI-Prüfliste und die App-Ressourcen. Diesen Ordner als App-Payload an den Installer übergeben. Er enthält keine Modelle. Der Build startet keine Dienste und ruft keinen Installer auf.

Die folgenden optionalen Diagnosen starten keine GUI und keine KI-Modelle.

```powershell
.\out\windows-x64\AI-Suite\AI-Suite-CLI.exe --version
.\out\windows-x64\AI-Suite\AI-Suite-CLI.exe --system
.\out\windows-x64\AI-Suite\AI-Suite-CLI.exe --runtime-check
.\out\windows-x64\AI-Suite\AI-Suite-CLI.exe --ui-check
```

Für den reinen Starter- und Distributionsbuild ohne die eingebettete Laufzeit genügt `python -B .\app\scripts\build_desktop.py .\out\desktop --platform windows`. Das Ergebnis `out\desktop\AI-Suite-Windows-x64.zip` ist ein Zwischenprodukt. Mit `--platform both` entsteht zusätzlich das Linux-x64-Archiv.

## Version und SharedSetup

- Versionsquelle ist `VERSION` in `app/suite_updates.py`. Der Builder liest diesen Wert und vergleicht ihn mit `Version` in `windows/sharedsetup/suite.json`. Auch `SUITE_VERSION` im Core, OpenAPI, Go-Starter und Update-Tags müssen übereinstimmen.
- Das aktive App-Profil ist `windows/sharedsetup/suite.json` mit Id `suite` und Entry `AI-Suite.exe`. Die Preserve-Liste schützt vorhandene Konfigurationen. Der Eintrag für den Standardordner ist ein Produktstandard. Persönliche Pfade und Freigaben gehören ausschließlich auf das Zielsystem.
- Die v3-Integration steckt in `app/qwen4-stack/suite_v3.py`, `app/scripts/role_guard.py` und `app/scripts/runtime_select.py`. Der Windows-Client liest `HKLM\SOFTWARE\App-Verbund\SharedSetup\v3` in Registry64, Wert `PythonApproval` vom Typ REG_SZ. Der Installer muss beide Profile prüfen. Die Suite nutzt die Rollen `ai` und `training` mit gemeinsamer Basis. Die gebündelte Laufzeit bleibt Standard. Eine ungültige v3-Freigabe blockiert externe Suite-Interpreter. `suite-v3-preview.json` zeigt den Teststatus aus Linux und ist keine Freigabedatei.
- `windows/sharedsetup/suite-inventory.json` enthält die drei geprüften Altinventare mit relativen Namen und Hashes. Diese Datei liegt außerhalb des App-Ordners. Die Windows-Laufzeit-SBOM unter `windows/sharedsetup/Python-SBOM.cdx.json` beschreibt CPython und die 58 Paketversionen des geprüften Referenzbuilds.
- Für den bisherigen v2-Packer das zu seinen Hashes passende Release-Archiv `inputs/SharedSetup-win-x64.zip` separat bereitstellen. Der folgende optionale Befehl baut die App erneut, erzeugt den privaten Installer und liest dessen Inventar per `--info`. Das Ziel darf noch nicht existieren. Nicht für eine v3-Veröffentlichung verwenden.

```powershell
python -B .\windows\sharedsetup\build.py build .\inputs\SharedSetup-win-x64.zip .\inputs\python-3.14.11-embed-amd64.zip .\out\installer-v2 --baseline .\windows\sharedsetup\suite-inventory.json --baseline-sha256 5959ed2bb475b683b6e225a851a488747d7d72a5bda685bb12a36bff670d124b
if ($LASTEXITCODE -ne 0) { throw 'Installer build failed' }
python -B .\qa\check_version.py .\out\installer-v2
```

Erwartete Datei ist `out\installer-v2\AI-Suite-v1.5.5-SharedSetup-v2-win-x64.exe`. Die geprüften Digest-Werte der Engine stehen in `windows/sharedsetup/build.py`. Die älteren Teil-Updater sind als Quellen und Regressionstests enthalten. Die vollständige v3-App erfordert den gesamten Payload.

## Fehlende private und optionale Eingaben

- Für den normalen App-Build sind keine privaten Schlüssel, Konten oder Modellbestände notwendig. Die öffentlichen Laufzeitarchive und die gesperrten Abhängigkeiten müssen verfügbar sein.
- Für einen **v3-Installer** fehlen die geprüfte v3-Engine, ihre verbindlichen Release- und EXE-Hashes sowie deren Freigabe im Packer. Es ist kein Signaturschlüssel enthalten. Das SharedSetup-Projekt wird separat gepflegt.
- Der hier getestete Offline-Weg verwendet statt des Paketindex das private, nicht mitgelieferte Archiv `AI-Suite-Windows-x64-runtime.zip` aus dem früheren 1.5.5-Build. Den obigen Befehl für `stage_app.py` dafür um `--locked-runtime .\inputs\AI-Suite-Windows-x64-runtime.zip` ergänzen. Ausschließlich der durch SHA-256 und UI-Prüfliste gebundene Abhängigkeitsbestand wird übernommen. Der App-Code wird aus dieser ZIP neu gebaut. Der Hash des früheren Laufzeitarchivs ist `d9bfc43e4e15fede92bde2340bf48924ac52c9230f8cf6538603bd129d09e449`.
- Historische Wine- und Migrationstests benötigen zusätzlich ihre jeweiligen alten Testarchive und isolierten Testpräfixe. Echte Companion-Apps, CUDA, Unsloth und lokale Modelle sind separate Integrationen. Die INI-Dateien unter `app/models` sind benötigte Profilvorlagen ohne Gewichte.

## Prüfen

Vor dem Build die interne Prüfliste mit `sha256sum -c SHA256SUMS` oder dem folgenden PowerShell-Befehl prüfen.

```powershell
Get-Content .\SHA256SUMS | ForEach-Object {
    $expected, $file = $_ -split '  ', 2
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected) { throw $file }
}
python -B .\app\scripts\check_public.py
```

Für die isolierte Linux-Regression mit CPython 3.14.11, Go und bereits vorhandenen Testabhängigkeiten aus `app/requirements.lock` den Befehl `PYTHON_JIT=1 python3.14 -B qa/check_v3.py` verwenden. Die Test- und Buildskripte sind in `qa/`, `app/scripts/`, `app/update/` und `windows/` enthalten. Die vorhandenen GitHub-Workflows bleiben unter `app/.github/workflows/` erhalten. Sie setzen `app/` als Repository-Wurzel voraus. Die Lizenz der App und die Hinweise befinden sich in `app/LICENSE`, `app/NOTICE.md` und `app/THIRD_PARTY.md`. Weitere Lizenztexte für die bisherige Installer-Integration stehen unter `windows/sharedsetup/licenses/`.
