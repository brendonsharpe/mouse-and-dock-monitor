param([string]$Compiler = $env:INNO_ISCC)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
if (-not $Compiler) {
    $roots = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, "$env:LOCALAPPDATA\Programs")
    foreach ($root in $roots) {
        if (-not $root) { continue }
        $candidate = Join-Path $root 'Inno Setup 7\ISCC.exe'
        if (Test-Path $candidate) { $Compiler = $candidate; break }
    }
}
if (-not $Compiler -or -not (Test-Path $Compiler)) { throw 'Install Inno Setup 7 or set INNO_ISCC to ISCC.exe.' }
$version = (Get-Item $Compiler).VersionInfo
Write-Host "ISCC file version: $($version.FileVersion); product version: $($version.ProductVersion)"
# Query the compiler engine, not the executable resource metadata.
$engineVersion = (& $Compiler --version 2>&1 | Out-String).Trim()
$versionExit = $LASTEXITCODE
Write-Host "ISCC engine version: $engineVersion"
if ($versionExit -ne 0 -or $engineVersion -notmatch '(?im)^\s*(?:Inno Setup(?: Compiler(?: Engine)?)?\s+(?:version\s+)?)?7(?:\.\d+){1,3}(?:\s|$)') {
    throw "Unable to verify Inno Setup compiler major version 7 (exit $versionExit)."
}
$payloadHash = (Get-FileHash dist/MouseAndDockMonitor.exe -Algorithm SHA256).Hash
& $Compiler "/DPayloadSHA256=$payloadHash" build/installer.iss
if ($LASTEXITCODE -ne 0) { throw "Installer compilation failed: $LASTEXITCODE" }
$appVersion = (Get-Item dist/MouseAndDockMonitor.exe).VersionInfo.FileVersion
$setupVersion = (Get-Item dist/MouseAndDockMonitorSetup.exe).VersionInfo.FileVersion
if (-not $appVersion -or $appVersion -ne "$setupVersion".Trim()) {
    throw "File version mismatch: app $appVersion, setup $setupVersion"
}
@('MouseAndDockMonitor.exe','MouseAndDockMonitorSetup.exe') | ForEach-Object {
    $hash = (Get-FileHash (Join-Path dist $_) -Algorithm SHA256).Hash
    "$hash  $_"
} | Set-Content dist/SHA256.txt -Encoding ascii
