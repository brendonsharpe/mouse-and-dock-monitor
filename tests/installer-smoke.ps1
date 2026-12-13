# Run only on a disposable Windows CI user, never on a developer's live profile.
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$app = Join-Path $env:LOCALAPPDATA 'Programs\RazerDockMonitor'
$data = Join-Path $env:LOCALAPPDATA 'RazerDockMonitor'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$conflicts = @()
if (Test-Path $app) { $conflicts += "Installation directory: $app" }
if (Test-Path $data) {
    $conflicts += "Application data directory: $data"
    $conflicts += @(Get-ChildItem -LiteralPath $data -Force | ForEach-Object { "Existing entry: $($_.Name)" })
}
if (Get-ItemProperty $key -Name RazerDockMonitor -ErrorAction SilentlyContinue) { $conflicts += "Startup registration: $key\RazerDockMonitor" }
if ($conflicts.Count -gt 0) { throw ("Smoke test requires a clean disposable profile: " + ($conflicts -join '; ')) }
function Run-Checked($file, $arguments, $expectedExit = 0, $expectedLog = '') {
    Write-Host "Running $file $arguments"
    $log = Join-Path $env:TEMP ("razer-installer-smoke-{0}.log" -f [guid]::NewGuid())
    if ($file -like '*Setup.exe' -or $file -like '*unins000.exe') {
        $arguments += " /LOG=""$log"""
    }
    # Start-Process -Wait waits for the process tree, unlike Process.WaitForExit.
    # Bound the wait with a job; do not forcibly terminate the installer.
    $job = Start-Job -ScriptBlock {
        param($exe, $argsString)
        $ErrorActionPreference = 'Stop'
        $p = Start-Process -FilePath $exe -ArgumentList $argsString -Wait -PassThru
        $p.ExitCode
    } -ArgumentList $file, $arguments
    try {
        if (-not (Wait-Job $job -Timeout 120)) { throw "Timed out: $file" }
        $exitCode = Receive-Job $job -ErrorAction Stop
        if ($job.State -ne 'Completed' -or $null -eq $exitCode -or ($expectedExit -eq -1 -and $exitCode -eq 0) -or ($expectedExit -ne -1 -and $exitCode -ne $expectedExit)) {
            throw "Failed: $file ($exitCode)"
        }
        if ($expectedLog -and (-not (Test-Path $log) -or -not (Select-String -LiteralPath $log -SimpleMatch $expectedLog -Quiet))) {
            throw "Expected rejection not recorded: $expectedLog"
        }
    }
    finally {
        if (Test-Path $log) {
            try { Get-Content $log -ErrorAction Stop }
            catch { Write-Warning "Unable to read diagnostic log: $_" }
        }
        # Leave unique logs for the disposable runner to clean up.
        if ($job.State -ne 'Running') { Remove-Job $job }
    }
}
$setup = Join-Path $PWD 'dist\MouseAndDockMonitorSetup.exe'
$payload = Join-Path $PWD 'dist\MouseAndDockMonitor.exe'
$installed = Join-Path $app 'RazerDockMonitor.exe'
$payloadHash = (Get-FileHash -LiteralPath $payload -Algorithm SHA256).Hash
function Assert-InstalledPayload {
    if ((Get-FileHash "$app\NOTICES.txt").Hash -ne (Get-FileHash dist/NOTICES.txt).Hash) { throw "Installed notices mismatch" }
    if (-not (Test-Path -LiteralPath $installed)) { throw 'Missing installed executable' }
    $actual = (Get-FileHash -LiteralPath $installed -Algorithm SHA256).Hash
    if ($actual -ne $payloadHash) { throw "Installed executable checksum mismatch: expected $payloadHash, actual $actual" }
    Write-Host "Installed executable SHA256 verified: $actual"
}
function Set-SameVersionStalePayload {
    # Change the PE overlay without changing the embedded Windows file version.
    $version = [Diagnostics.FileVersionInfo]::GetVersionInfo($installed).FileVersion
    if (-not $version) { throw 'Missing executable version metadata' }
    $stream = [IO.File]::Open($installed, [IO.FileMode]::Append, [IO.FileAccess]::Write, [IO.FileShare]::None)
    try { $stream.WriteByte(42) } finally { $stream.Dispose() }
    if ([Diagnostics.FileVersionInfo]::GetVersionInfo($installed).FileVersion -ne $version) { throw 'Stale fixture changed file version' }
    if ((Get-FileHash -LiteralPath $installed).Hash -eq $payloadHash) { throw 'Stale fixture did not change checksum' }
    Write-Host "Seeded different executable with identical file version: $version"
}
New-Item -ItemType Directory $data | Out-Null
$marker = Join-Path $data 'settings.json'
'{"installerSmokeMarker":true}' | Set-Content $marker
$hash = (Get-FileHash $marker).Hash
New-ItemProperty $key -Name RazerDockMonitor -Value '"C:\portable\RazerDockMonitor.exe" --startup' -Force | Out-Null
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
Assert-InstalledPayload
if (-not (Test-Path "$app\RazerDockMonitor.exe")) { throw 'Missing executable' }
if (-not (Test-Path (Join-Path ([Environment]::GetFolderPath('Programs')) 'Mouse and Dock Monitor.lnk'))) { throw 'Missing Start Menu shortcut' }
if (-not (Test-Path (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Mouse and Dock Monitor.lnk'))) { throw 'Missing desktop shortcut' }
$expected = '"' + "$app\RazerDockMonitor.exe" + '" --startup'
if ((Get-ItemPropertyValue $key RazerDockMonitor) -ne $expected) { throw 'Startup migration failed' }
Run-Checked "$app\RazerDockMonitor.exe" '--smoke-test'
# Simulate an upgrade with the old, installer-owned shortcut names.
$oldDesktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Razer Dock Monitor.lnk'
$oldMenu = Join-Path ([Environment]::GetFolderPath('Programs')) 'Razer Dock Monitor.lnk'
Move-Item (Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Mouse and Dock Monitor.lnk') $oldDesktop
Move-Item (Join-Path ([Environment]::GetFolderPath('Programs')) 'Mouse and Dock Monitor.lnk') $oldMenu
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
Assert-InstalledPayload
if ((Test-Path $oldDesktop) -or (Test-Path $oldMenu)) { throw 'Legacy shortcuts remain' }
foreach ($folder in 'DesktopDirectory','Programs') {
    $shortcut = Join-Path ([Environment]::GetFolderPath($folder)) 'Mouse and Dock Monitor.lnk'
    if (-not (Test-Path $shortcut)) { throw 'Missing migrated shortcut' }
}
Set-SameVersionStalePayload
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=startup'
Assert-InstalledPayload
$desktop = Join-Path ([Environment]::GetFolderPath('DesktopDirectory')) 'Mouse and Dock Monitor.lnk'
if (Test-Path $desktop) { throw 'Desktop opt-out ignored' }
Remove-ItemProperty $key -Name RazerDockMonitor
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
Assert-InstalledPayload
if (Get-ItemProperty $key -Name RazerDockMonitor -ErrorAction SilentlyContinue) { throw 'Upgrade reenabled startup' }
if (Test-Path $desktop) { throw 'Upgrade recreated desktop shortcut' }
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /MERGETASKS=startup'
Assert-InstalledPayload
if (Test-Path $desktop) { throw 'Merge recreated desktop shortcut' }
if ((Get-ItemPropertyValue $key RazerDockMonitor) -ne $expected) { throw 'Merge did not enable startup' }
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=startup,desktopicon'
Assert-InstalledPayload
if ((Get-ItemPropertyValue $key RazerDockMonitor) -ne $expected) { throw 'Explicit startup selection ignored' }
if (-not (Test-Path $desktop)) { throw 'Explicit desktop selection ignored' }
if ((Get-FileHash $marker).Hash -ne $hash) { throw 'Settings changed on reinstall' }
# Use a genuine PE with newer fixed version metadata, not a filename or text marker.
# The CI Python interpreter is version 3.12 and is never executed as the monitor.
$newer = (Get-Command python.exe -ErrorAction Stop).Source
$newerInfo = [Diagnostics.FileVersionInfo]::GetVersionInfo($newer)
if ($newerInfo.FileMajorPart -lt 1) { throw 'Newer PE fixture lacks suitable version metadata' }
Copy-Item -LiteralPath $newer -Destination $installed -Force
$newerHash = (Get-FileHash -LiteralPath $installed).Hash
if ($newerHash -eq $payloadHash) { throw 'Newer fixture equals payload' }
Write-Host "Seeded newer executable: $($newerInfo.FileVersion)"
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=' 7 'A newer Mouse and Dock Monitor is installed. Downgrade is not supported.'
if ((Get-FileHash -LiteralPath $installed).Hash -ne $newerHash) { throw 'Downgrade replaced newer executable' }
if ((Get-FileHash $marker).Hash -ne $hash) { throw 'Downgrade changed settings' }
if ((Get-ItemPropertyValue $key RazerDockMonitor) -ne $expected) { throw 'Downgrade changed startup' }
if (-not (Test-Path $desktop)) { throw 'Downgrade removed desktop shortcut' }
Write-Host 'Downgrade rejection verified; newer executable and preferences preserved'
# An unreadable version must never be overwritten silently.
[IO.File]::WriteAllText($installed, 'unreadable version fixture')
$unknownHash = (Get-FileHash -LiteralPath $installed).Hash
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' 7 'Existing executable version is unreadable.'
if ((Get-FileHash -LiteralPath $installed).Hash -ne $unknownHash) { throw 'Unknown version overwritten' }
Write-Host 'Unknown version rejection verified'
Copy-Item -LiteralPath $payload -Destination $installed -Force
$created = $false
$lock = [Threading.Mutex]::new($false, 'Local\RazerDockMonitorInstall', [ref]$created)
try {
    if (-not $created) { throw 'Unexpected preexisting install lock' }
    Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' 7 'Unable to acquire installation lock.'
    Assert-InstalledPayload
    Write-Host 'Competing installation rejected'
    Run-Checked "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART' -1 'Uninstall lifecycle lock or shutdown rejected.'
    Assert-InstalledPayload
    if ((Get-ItemPropertyValue $key RazerDockMonitor) -ne $expected -or -not (Test-Path $desktop)) { throw 'Competing uninstall changed preferences' }
    Write-Host 'Competing uninstall rejected'
} finally { $lock.Dispose() }
# Compile isolated negative fixtures from the production script. No runtime fault switches.
$fixtureDir = Join-Path $env:TEMP ("razer-negative-" + [guid]::NewGuid())
New-Item -ItemType Directory $fixtureDir | Out-Null
function New-NegativeSetup($name, $checksum, $extra = @()) {
    & $env:INNO_ISCC "/O$fixtureDir" "/F$name" "/DPayloadSHA256=$checksum" @extra build/installer.iss | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "Negative fixture compilation failed: $name" }
    Join-Path $fixtureDir "$name.exe"
}
$badSetup = New-NegativeSetup 'ChecksumSetup' ('0' * 64)
$failSetup = New-NegativeSetup 'RollbackSetup' $payloadHash @('/DTestPreferenceFailure=1')
$approvalKey = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
New-Item $approvalKey -Force | Out-Null
[byte[]]$approval = @(3,0,0,0,1,2,3,4,5,6,7,8)
New-ItemProperty $approvalKey -Name RazerDockMonitor -PropertyType Binary -Value $approval -Force | Out-Null
$desktopHash = (Get-FileHash $desktop).Hash
$startMenuHash = (Get-FileHash (Join-Path ([Environment]::GetFolderPath('Programs')) 'Mouse and Dock Monitor.lnk')).Hash
Set-SameVersionStalePayload
$oldHash = (Get-FileHash $installed).Hash
function Assert-Rollback {
    if ((Get-FileHash $installed).Hash -ne $oldHash) { throw 'Rollback did not restore original executable' }
    if ((Get-FileHash $marker).Hash -ne $hash) { throw 'Rollback changed settings' }
    if ((Get-ItemPropertyValue $key RazerDockMonitor) -ne $expected) { throw 'Rollback changed startup' }
    if ([Convert]::ToBase64String((Get-ItemPropertyValue $approvalKey RazerDockMonitor)) -ne [Convert]::ToBase64String($approval)) { throw 'Rollback changed approval' }
    if ((Get-FileHash $desktop).Hash -ne $desktopHash) { throw 'Rollback changed desktop shortcut' }
    if ((Get-FileHash (Join-Path ([Environment]::GetFolderPath('Programs')) 'Mouse and Dock Monitor.lnk')).Hash -ne $startMenuHash) { throw 'Rollback changed Start Menu shortcut' }
}
Run-Checked $badSetup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=' -1 'Installed executable checksum mismatch.'
Assert-Rollback
Write-Host 'Checksum mismatch rejection and executable rollback verified'
Run-Checked $failSetup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=startup' -1 'Injected preference configuration failure.'
Assert-Rollback
Write-Host 'Preference failure rollback verified'
Remove-ItemProperty $approvalKey -Name RazerDockMonitor
Copy-Item -LiteralPath $payload -Destination $installed -Force
# Start the actual installed monitor, wait for its native window, then upgrade.
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class MonitorWindow {
    [DllImport("user32.dll", CharSet=CharSet.Unicode)]
    public static extern IntPtr FindWindow(string cls, string title);
}
'@
$monitor = Start-Process -FilePath $installed -ArgumentList '--startup' -PassThru
try {
    $deadline = [DateTime]::UtcNow.AddSeconds(45)
    while ([MonitorWindow]::FindWindow('RazerDockMonitorWindow','RazerDockMonitor') -eq [IntPtr]::Zero) {
        if ($monitor.HasExited -or [DateTime]::UtcNow -gt $deadline) { throw 'Actual monitor did not become ready' }
        Start-Sleep -Milliseconds 250
    }
    Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /TASKS=startup,desktopicon'
    if (-not $monitor.WaitForExit(15000)) { throw 'Monitor parent did not exit' }
    if ($monitor.ExitCode -ne 0) { throw 'Monitor did not exit cleanly' }
    if ([MonitorWindow]::FindWindow('RazerDockMonitorWindow','RazerDockMonitor') -ne [IntPtr]::Zero) { throw 'Monitor window remains' }
    Assert-InstalledPayload
    Write-Host 'Running monitor upgrade verified'
} finally {
    # No forced termination; disposable runner cleans up on failure.
    $monitor.Dispose()
}
# Verify unrelated Start Menu shortcut survives setup and uninstall.
$startMenu = Join-Path ([Environment]::GetFolderPath('Programs')) 'Mouse and Dock Monitor.lnk'
Remove-Item -LiteralPath $startMenu
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($startMenu)
$link.TargetPath = "$env:WINDIR\System32\notepad.exe"
$link.Save()
$foreignHash = (Get-FileHash $startMenu).Hash
Run-Checked $setup '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
if ((Get-FileHash $startMenu).Hash -ne $foreignHash) { throw 'Unrelated Start Menu shortcut overwritten' }
# Restore the original payload solely for the remaining uninstall scenario.
Copy-Item -LiteralPath $payload -Destination $installed -Force
Assert-InstalledPayload
Run-Checked "$app\unins000.exe" '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
if (Test-Path "$app\RazerDockMonitor.exe") { throw 'Executable remains' }
if (Test-Path $desktop) { throw 'Desktop shortcut remains' }
if (-not (Test-Path $startMenu) -or (Get-FileHash $startMenu).Hash -ne $foreignHash) { throw 'Unrelated Start Menu shortcut removed or modified' }
Remove-Item -LiteralPath $startMenu
Write-Host 'Unrelated Start Menu shortcut preserved through setup and uninstall'
if (Get-ItemProperty $key -Name RazerDockMonitor -ErrorAction SilentlyContinue) { throw 'Startup remains' }
if ((Get-FileHash $marker).Hash -ne $hash) { throw 'Settings changed on uninstall' }
