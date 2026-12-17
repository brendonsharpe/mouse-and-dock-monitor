# Mouse and Dock Monitor v0.8.0

Monitor your wireless Razer Viper Ultimate from the Windows tray and control mouse and Mouse Dock Chroma lighting independently.

> **Exit Razer Synapse before using Mouse and Dock Monitor.** Synapse can take control of the mouse and dock, interrupting monitoring and lighting. If you lose the connection, exit Synapse from the system tray. The monitor retries automatically. You can leave Synapse installed.

- Pick a battery, mouse or percentage icon. A green animation indicates charging and a checkmark indicates full charge.
- Set low and full battery alerts, customize battery colors and preview brightness changes live.
- Left-click for Settings or right-click for the tray menu. **Save** keeps Settings open. **Done** saves and closes it.

## Windows x64 downloads

Install the [Microsoft Visual C++ x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) if needed. Exit any previous copy first.

- **Installer** — Download and run `MouseAndDockMonitorSetup.exe`. Existing Razer Dock Monitor settings are retained.
- **Portable** — Keep `MouseAndDockMonitor.exe` and `NOTICES.txt` together in a permanent folder.

Both executables are unsigned. Edge may flag an uncommon download and SmartScreen may show “Unknown publisher.” On managed devices, ask IT for approval before installation. Compare your download with `SHA256.txt` using the [verification instructions](https://github.com/brendonsharpe/mouse-and-dock-monitor/blob/v0.8.0/SECURITY.md#downloads). If security software blocks the download, stop and report the warning.

## Compatibility

Hardware tested on Windows 10 x64. Windows 11 x64 testing covered monitoring, startup, mouse and dock lighting, and automatic recovery after exiting Synapse. Wired operation and other models are unsupported. Windows can silence alerts. Preview cannot restore an unknown unmanaged effect.

[Setup, screenshots and removal instructions](https://github.com/brendonsharpe/mouse-and-dock-monitor/blob/v0.8.0/docs/USER_GUIDE.md)
