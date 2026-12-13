# Only for a disposable GitHub-hosted Windows runner. Never change a user's PC.
param([Parameter(Mandatory)][string]$Folder)
$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:GITHUB_ACTIONS -ne 'true') {
    throw 'Requires a GitHub-hosted runner'
}
if (!(Get-MpComputerStatus).AntivirusEnabled) { throw 'Defender unavailable' }
Update-MpSignature -ErrorAction Continue
$status = Get-MpComputerStatus
$status | Format-List AntivirusSignatureVersion, AntivirusSignatureLastUpdated
if (!$status.AntivirusSignatureLastUpdated -or $status.AntivirusSignatureLastUpdated -lt (Get-Date).AddDays(-3)) {
    throw 'Stale Defender signatures'
}
$scanner = (Get-ChildItem "$env:ProgramData\Microsoft\Windows Defender\Platform\*\MpCmdRun.exe" |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
# The hosted image excludes whole drives. Restore scan coverage on the system drive.
$drive = [IO.Path]::GetPathRoot($env:USERPROFILE)
if ((Get-MpPreference).ExclusionPath -contains $drive) {
    Remove-MpPreference -ExclusionPath $drive
}
$target = Join-Path $env:USERPROFILE "Documents\Scan-$([guid]::NewGuid())"
New-Item -ItemType Directory -Path $target | Out-Null
for ($i=0; $i -lt 12; $i++) {
    Start-Sleep -Seconds 3
    & $scanner -CheckExclusion -Path $target
    if ($LASTEXITCODE -eq 1) { break }
}
if ($LASTEXITCODE -ne 1) { throw "Could not verify Defender coverage" }
Get-MpPreference | Format-List ExclusionPath
$files = @(Get-ChildItem $Folder -File -Recurse -Include *.zip,*.exe)
if ($files.Count -lt 2) { throw 'Missing scan inputs' }
foreach ($file in $files) {
    $copy = Join-Path $target "$([guid]::NewGuid())-$($file.Name)"
    $hash = (Get-FileHash $file.FullName).Hash
    Copy-Item -LiteralPath $file.FullName -Destination $copy
    Write-Host "$file SHA256 $hash"
    $output = & $scanner -Scan -ScanType 3 -File $copy
    $result = $LASTEXITCODE
    Write-Host ($output -join ' ')
    if ($result -ne 0 -or $output -match 'skipped' -or !($output -match 'found no threats')) {
        throw "Incomplete or failed scan for $file"
    }
    if ((Get-FileHash $copy).Hash -ne $hash -or (Get-FileHash $file.FullName).Hash -ne $hash) { throw 'Scanned file changed' }
}
if (Get-MpThreatDetection) { throw 'Defender reported a detection' }
