# Windows development

Use Windows 10 or 11 x64 and Python 3.12 x64 with Tcl/Tk. Exit any running copy before testing. Running from source uses the same settings and devices as an installed copy.

## From source

Run these commands in PowerShell from the project root.

```powershell
py -3.12 -m unittest discover -v
py -3.12 src/monitor.pyw
```

Tests that call Windows APIs require Windows. Hardware diagnostics in tools communicate directly with the dock. They are optional and are excluded from the packaged app.

## Packaging

Install the [Microsoft Visual C++ x64 runtime](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) and Inno Setup 7.1.1 x64. Run `.\build.ps1 -Installer` in PowerShell. Omit the installer switch for a portable build. The script creates a virtual environment and installs hash-checked wheels.

Keep NOTICES.txt alongside the portable executable in dist. Verify the application and installer against SHA256.txt before testing. The Windows workflow also verifies the embedded notices, runs installer integration tests and checks both executables with Defender. It uploads a test artifact without publishing a release.

Run installer integration tests only on a disposable Windows profile. They change startup registration and install and uninstall the app. The Defender script is restricted to GitHub-hosted runners.

Before distribution, check upgrades, USB reconnection, sleep and resume, dock and mouse lighting restoration, tray behavior and alerts on actual hardware. Review the [third-party notices](../THIRD_PARTY_NOTICES.md) whenever updating dependencies.
