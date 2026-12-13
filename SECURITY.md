# Security

## Reporting a concern

Keep suspected vulnerabilities private. In a private development repository, contact the maintainer through the private channel used to arrange testing. For a public release, use **Security → Report a vulnerability** on the project’s GitHub page if available. If the button is missing, ask for a private contact method without posting technical details.

Include the release or build number, Windows version, device model, affected file, observed behavior and the shortest safe reproduction steps. For download warnings include the exact message and SHA-256 if available. Remove signed URLs, tokens, serial numbers, personal paths and account details. Avoid attaching unredacted logs or executables.

## Downloads

Windows builds are unsigned. Leave security protections enabled. If a browser or antivirus blocks a download, stop and report the warning. Never install a project-specific root certificate or add an antivirus exclusion.

Use the checksums from the corresponding release. Run this in PowerShell from the extracted directory.

```powershell
Get-Content .\SHA256.txt
Get-FileHash .\MouseAndDockMonitor.exe, .\MouseAndDockMonitorSetup.exe -Algorithm SHA256 | Format-List
```

Check each hash against the matching filename. A mismatch means the file should not be used. A match verifies consistency with the manifest. It does not prove publisher identity or safety.

## Local data

Settings and optional diagnostic logs are under `%LOCALAPPDATA%\RazerDockMonitor`. The application uses the current user's startup registration when enabled. Uninstall can leave settings and logs in place.
