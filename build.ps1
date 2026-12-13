param([switch]$Installer)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Check-Native { if ($LASTEXITCODE -ne 0) { throw "Native command failed: $LASTEXITCODE" } }
py -3.12-64 -m venv .venv
Check-Native
$python = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
& $python -m pip install --force-reinstall -r build/requirements-build.txt
Check-Native
& $python -m unittest discover -v
Check-Native
& $python build/notices.py
Check-Native
& $python build/make_icon.py
Check-Native
& $python -m PyInstaller --clean --noconfirm --workpath .build --distpath dist build/MouseAndDockMonitor.spec
Check-Native
$exe = Join-Path $PSScriptRoot 'dist\MouseAndDockMonitor.exe'
$p = Start-Process -FilePath $exe -ArgumentList '--smoke-test' -PassThru
if (-not $p.WaitForExit(60000)) { $p.Kill(); throw 'Executable smoke test timed out' }
if ($p.ExitCode -ne 0) { throw "Executable smoke test failed: $($p.ExitCode)" }
Get-FileHash -Algorithm SHA256 $exe
if ($Installer) { & "$PSScriptRoot\build\installer.ps1" }
