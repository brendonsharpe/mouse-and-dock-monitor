# <img src="docs/images/icon.png" width="36" alt=""> Mouse and Dock Monitor

Check your wireless Viper Ultimate’s battery in the Windows system tray and control the mouse and Mouse Dock Chroma lighting without Razer Synapse.

> **Fully exit Razer Synapse from the system tray.** Closing its window can leave it running and interfere with battery monitoring and lighting. The monitor reconnects automatically when Synapse exits. Uninstalling Synapse is optional.

> **The installer and portable app are unsigned.** Edge may flag an uncommon download. Windows SmartScreen may show “Windows protected your PC” or “Unknown publisher.” If blocked, stop and leave protections enabled. On a managed PC, contact IT.

## Getting started

1. From [Releases](https://github.com/brendonsharpe/mouse-and-dock-monitor/releases), choose `MouseAndDockMonitorSetup.exe` for installation or `MouseAndDockMonitor.exe` plus `NOTICES.txt` for portable use. If no release is listed, [build from source](docs/DEVELOPMENT.md).
2. [Check the download](SECURITY.md#downloads) and [install the x64 runtime if needed](docs/USER_GUIDE.md#start-monitoring). Exit any running copy before starting the new one.
3. Left-click the tray icon for **Settings**. Under **Lighting**, select a device, try **Preview**, then **Save**.

| Feature | What you can do |
| --- | --- |
| Battery monitoring | Choose a battery, mouse or percentage icon and optional low and full battery alerts. |
| Lighting | Choose Unmanaged, Battery level, Static, Breathing, Random breathing, Spectrum cycling or Off for each device. |
| Brightness | Adjust each device independently from 0–100% with live preview. |
| Reconnection | Resume monitoring automatically after USB or KVM switching. |

**Compatibility** · Windows 10 and 11 x64. Hardware tested on Windows 10 with the wireless Razer Viper Ultimate and Mouse Dock Chroma. Windows 11 x64 testing covered monitoring, startup, mouse and dock lighting, and automatic recovery after exiting Synapse. Wired operation and other models are unsupported.

[User guide and screenshots](docs/USER_GUIDE.md) · [Changelog](CHANGELOG.md) · [Build and test instructions](docs/DEVELOPMENT.md) · [Security](SECURITY.md)

Independent project, unaffiliated with Razer. The executables are unsigned. See the [MIT license](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md).
