# Mouse and Dock Monitor user guide

## Razer Synapse

> **Fully exit Razer Synapse from the system tray.** Closing its window can leave it running and interfere with battery monitoring and lighting. The monitor reconnects automatically when Synapse exits. Uninstalling Synapse is optional.

If Synapse starts with Windows, disable its startup entry under **Settings → Apps → Startup**. If you no longer use Synapse, you can uninstall it under **Settings → Apps → Installed apps**. Keep it installed if you need it for other devices.

## Start monitoring

**Before running the installer or portable app**, [verify the download](../SECURITY.md#downloads). Both files are unsigned. If SmartScreen displays “Windows protected your PC,” choose **Don’t run** and review the warning. On a managed device, contact IT.

For v0.8.0, install or repair the [Microsoft Visual C++ x64 Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist) if needed. The installer checks for an installed x64 runtime. If Microsoft’s setup reports `0x80070666`, another version is already installed. Leave it in place if the app runs. Keep NOTICES.txt with the portable executable.

The installer creates a Start Menu shortcut and offers desktop and startup shortcuts. For portable use, move the EXE to its permanent folder before enabling **Start with Windows**.

Left-click the tray icon to open Settings. Right-click to refresh the battery reading, open **Settings** or exit. If the icon is hidden, check the tray overflow menu. Launching the app again opens Settings.

## Set battery colors

On **Battery**, choose how often to check the battery, charging status and device connection. Shorter intervals update readings more often.

When discharging, the tray uses the same five color bands as devices in **Battery level** mode. All three tray styles animate in green while charging and show solid green with a checkmark at full charge. Charging does not override the dock or mouse lighting colors. The first matching **Above (%)** row wins. With the defaults, 81% uses green and exactly 80% uses the next row. Click a swatch to change its color or **Preview dock** to try it on the dock.

## Appearance and alerts

In **General**, choose System, Light or Dark. System follows the Windows app color preference. Pick a Battery, Mouse or Percentage tray icon. Choosing an icon immediately previews it in the Windows tray. Percentage displays the numeric charge with a colored bar underneath. General also controls startup and diagnostic logging. Some errors are logged even when diagnostics are off. See [local files and log cleanup](../SECURITY.md#local-data).

In **Notifications**, optionally enable low battery and full charge alerts. Both start off. The low alert fires while discharging at or below your threshold (20% by default) and resets after the reading rises three points above it or reaches 100%. A full alert requires a 100% reading while docked. Choose **Test notification** to send a sample without enabling either alert. Windows may deliver it silently to Action Center or Notification Center. Battery readings and thresholds use whole percentages. Only an actual full reading displays 100%.

![Settings showing polling intervals, five battery colors and separate lighting controls](images/settings.png)

*Both screenshots show the application dialogs rendered with Tk on Linux. Windows styling may differ.*

## Configure lighting

Open **Lighting** and select either device card. The dock starts in Battery level mode at 100% brightness. The mouse starts in Unmanaged mode with a stored brightness of 50%.

| Mode | Behavior |
| --- | --- |
| Unmanaged | Leaves the device’s current lighting alone. Battery monitoring continues. |
| Battery level | Displays the shared battery color. If the reading disappears, the mouse keeps its last battery color. The dock can breathe in a chosen color or switch off. |
| Static | Shows a steady primary color. |
| Breathing | Fades the primary color in and out at the device’s own speed. |
| Random breathing | Lets the device choose changing breathing colors. |
| Spectrum cycling | Cycles through colors automatically. |
| Off | Turns lighting off and keeps the brightness preference for later. |

![Dock lighting set to Battery level with the disconnected breathing option visible](images/dock.png)

## Preview and save

**If the saved mode is Unmanaged**, the app cannot read back the original lighting. Accepting the warning and previewing another mode can leave that effect on the device after you cancel. Avoid running other RGB utilities at the same time.

1. Select **Preview** to try changes on the selected device. Drag the brightness slider to see live adjustments. Changes made with preview off stay in the draft.
2. **Stop preview** restores saved managed lighting. Switching pages or devices also stops preview and keeps your edits in Settings.
3. Choose **Save** to apply and store all drafts. Settings stays open and displays a brief confirmation. **Done** saves and closes the window. **Cancel** or closing Settings discards only edits made since the last save and restores the saved tray icon.

If you exit the application during preview, it attempts to restore saved managed lighting before shutdown. A disconnected device may prevent restoration.

## Upgrading from Razer Dock Monitor

Exit the previous copy and run MouseAndDockMonitorSetup.exe. Setup reuses the existing installation identity, settings and startup preference. The installed process keeps the name RazerDockMonitor.exe so existing paths and pins continue working. Shortcuts managed by the installer use the new display name.

For portable use, disable **Start with Windows** in the old copy before switching. Move MouseAndDockMonitor.exe and NOTICES.txt to the permanent folder, then enable startup again if desired.

## Uninstall

Disable **Start with Windows**, save and exit from the tray menu. Closing Settings alone leaves the monitor running.

- **Installed copy** — In Windows Settings, open **Apps**, then **Apps & features** or **Installed apps**. Select **Mouse and Dock Monitor** and choose **Uninstall**.
- **Portable copy** — Delete the portable executable, its notices and any shortcuts you created.

To keep preferences for a future installation, leave the [local data folder](../SECURITY.md#local-data) in place. To remove saved data, delete that folder only if no other copy uses it. Earlier Razer Dock Monitor versions share it.

## Mouse works but dock lighting does not

Windows detects the mouse receiver and dock separately. If the app reports the dock as absent, bypass any extra USB hub between the computer and KVM. Try a direct USB data adapter or connect the dock directly to the computer. Once Windows detects the dock, try **Lighting → Dock → Preview** again.

## Known limitations

Only the wireless Viper Ultimate and Mouse Dock Chroma are supported. Both devices were tested on Windows 10 and 11 x64. Windows notification settings can silence banners. An unmanaged lighting effect cannot be read back, so previewing a change may leave the last effect on the device. The app cannot restore lighting while a device is disconnected.
