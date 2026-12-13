# <img src="docs/images/icon.png" width="36" alt=""> Mouse and Dock Monitor

Check your wireless Viper Ultimate’s battery in the Windows system tray and control the mouse and Mouse Dock Chroma lighting without Razer Synapse.

## Getting started

Version 0.8.0 is a source preview. [Build on Windows](docs/DEVELOPMENT.md) or run the application with Python 3.12 x64 and Tkinter. No binary release is available here yet.

1. Exit any running copy. From the repository root, run `py -3.12 src/monitor.pyw`.
2. Left-click the tray icon to open **Settings**.
3. Open **Lighting** and select the dock or mouse. Try **Preview**, then select **Save**.

| Feature | What you can do |
| --- | --- |
| Battery monitoring | Choose a battery, mouse or percentage icon and optional low and full battery alerts. |
| Lighting | Choose Unmanaged, Battery level, Static, Breathing, Random breathing, Spectrum cycling or Off for each device. |
| Brightness | Adjust each device independently from 0–100% with live preview. |
| Reconnection | Resume monitoring automatically after USB or KVM switching. |

**Compatibility** · Windows 10 and 11 x64. Hardware tested on Windows 10 with the wireless Razer Viper Ultimate and Mouse Dock Chroma. Windows 11 verification is pending. Wired operation and other models are unsupported.

[User guide and screenshots](docs/USER_GUIDE.md) · [Changelog](CHANGELOG.md) · [Build and test instructions](docs/DEVELOPMENT.md) · [Security](SECURITY.md)

Independent project, unaffiliated with Razer. The executables are unsigned. See the [MIT license](LICENSE) and [third-party notices](THIRD_PARTY_NOTICES.md).
