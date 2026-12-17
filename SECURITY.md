# Security

## Reporting a concern

Keep suspected vulnerabilities private. In a private development repository, contact the maintainer through the private channel used to arrange testing. For a public release, use **Security → Report a vulnerability** on the project’s GitHub page if available. If the button is missing, ask for a private contact method without posting technical details.

Include the release or build number, Windows version, device model, affected file, observed behavior and the shortest safe reproduction steps. For download warnings include the exact message and SHA-256 if available. Remove signed URLs, tokens, serial numbers, personal paths and account details. Avoid attaching unredacted logs or executables.

## Downloads

The v0.8.0 Windows executables are unsigned. Edge may report that a download “isn’t commonly downloaded.” Microsoft Defender SmartScreen may display “Windows protected your PC” and “Unknown publisher.” These messages describe reputation and publisher verification. They do not establish whether a file is safe.

If Windows blocks execution, choose **Don’t run**. On a managed PC, ask IT to review the software before installation. If your antivirus names a threat, follow its quarantine guidance and include the detection name in your report.

Leave security protections enabled. If a browser or antivirus blocks a download, stop and report the warning. Never install a project-specific root certificate or add an antivirus exclusion.

Use the checksums from the corresponding release. Run this in PowerShell from the extracted directory.

```powershell
Get-Content .\SHA256.txt
Get-FileHash .\MouseAndDockMonitor.exe, .\MouseAndDockMonitorSetup.exe -Algorithm SHA256 | Format-List
```

Check each hash against the matching filename. A mismatch means the file should not be used. A match verifies consistency with the manifest. It does not prove publisher identity or safety.

## Local data

Mouse and Dock Monitor reads the mouse and dock locally. It does not upload battery readings, settings or logs. Opening the project link launches GitHub in your browser.

Press **Win + R** and enter `%LOCALAPPDATA%\RazerDockMonitor` to find these files.

- `settings.json` stores preferences. Saving briefly uses `settings.tmp`.
- Diagnostic logging is off by default. When enabled, it writes `monitor.log` and keeps one previous log as `monitor.log.1`.
- Some errors can create `errors.log` even when diagnostic logging is off. Tracebacks may contain your Windows username and local file paths.

Turning off logging or uninstalling the app can leave these files behind. To clear logs, exit the app from the tray and delete only the log files. Keep `settings.json` to preserve your preferences. Review any excerpts before sharing them.

Enabling startup registers the app for the current Windows user.
