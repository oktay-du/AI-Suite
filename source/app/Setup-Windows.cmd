@echo off
setlocal
rem This source bootstrap cannot authenticate a shared interpreter. Use SharedSetup on managed hosts.
if exist "%~dp0.suite-runtime-31411" goto managed
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; $h=[Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine,[Microsoft.Win32.RegistryView]::Registry64); try { $k=$h.OpenSubKey('SOFTWARE\App-Verbund\SharedSetup\v3'); if ($k) { try { if ($k.GetValueNames() -contains 'PythonApproval') {exit 3} } finally {$k.Dispose()} } } finally {$h.Dispose()}"
if errorlevel 1 goto managed
set "PYTHON_JIT=1"
if "%SUITE_JIT%"=="0" set "PYTHON_JIT=0"
set "SUITE_SETUP_RUNTIME=%SUITE_PYTHON%"
if defined SUITE_SETUP_RUNTIME goto runtime
py -3.14 -I -c "import sys; sys.exit(sys.version_info[:3]!=(3,14,11) or sys.maxsize<2**32)" >nul 2>&1
if not errorlevel 1 goto launcher
for /f "delims=" %%P in ('uv python find --offline --no-python-downloads 3.14.11 2^>nul') do set "SUITE_SETUP_RUNTIME=%%P"
if defined SUITE_SETUP_RUNTIME goto runtime
python -I -c "import sys; sys.exit(sys.version_info[:3] != (3,14,11))" >nul 2>&1
if errorlevel 1 goto missing
set "SUITE_SETUP_RUNTIME=python"
:runtime
"%SUITE_SETUP_RUNTIME%" -I -B "%~dp0desktop_setup.py" %*
exit /b %errorlevel%
:launcher
py -3.14 -I -B "%~dp0desktop_setup.py" %*
exit /b %errorlevel%
:missing
echo Python 3.14.11 x64 required. See DESKTOP.md for an explicit interpreter path.
exit /b 1

:managed
echo Use the verified Suite launcher or SharedSetup. No source interpreter started.
exit /b 3
