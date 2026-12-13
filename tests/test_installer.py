"""Static installer contract tests; real compilation and install smoke run in CI."""
from pathlib import Path
import unittest
import re

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / 'build/installer.iss').read_text(encoding='utf-8')
VERSION_METADATA = (ROOT / 'build/version_info.txt').read_text(encoding='utf-8')
FIXED_VERSION = tuple(map(int, re.search(r'\bfilevers=\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)', VERSION_METADATA).groups()))
VERSION = '.'.join(map(str, FIXED_VERSION[:3]))
PACKED_VERSION = 'PackVersionComponents(' + ', '.join(map(str, FIXED_VERSION)) + ')'

class InstallerContract(unittest.TestCase):
    def test_per_user(self):
        self.assertIn('PrivilegesRequired=lowest', SCRIPT)
        self.assertIn(r'DefaultDirName={localappdata}\Programs\RazerDockMonitor', SCRIPT)
    def test_no_forced_shutdown(self):
        self.assertIn('CheckForMutexes(MonitorMutex)', SCRIPT)
        self.assertIn('PostMessageW(Wnd, $0010', SCRIPT)
        self.assertIn('CloseApplications=no', SCRIPT)
        self.assertNotIn('TerminateProcess', SCRIPT)
    def test_settings_preserved(self):
        self.assertNotIn('[UninstallDelete]', SCRIPT)
        self.assertNotIn('settings.json', SCRIPT)
    def test_startup_ownership(self):
        self.assertIn('if StartupOwned() then', SCRIPT)
        self.assertIn('RegWriteStringValue(HKCU', SCRIPT)
    def test_silent_launch(self):
        self.assertIn('skipifsilent', SCRIPT)
    def test_version(self):
        self.assertEqual(re.search(r'^#define AppVersion "([^"]+)"$', SCRIPT, re.M).group(1), VERSION)
        self.assertEqual(FIXED_VERSION[3], 0)
        product = tuple(map(int, re.search(r'\bprodvers=\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)', VERSION_METADATA).groups()))
        self.assertEqual(product, FIXED_VERSION)
        for field in ('FileVersion', 'ProductVersion'):
            self.assertEqual(re.search(r"StringStruct\('" + field + r"','([^']+)'\)", VERSION_METADATA).group(1), VERSION)

    def test_fresh_tasks_checked(self):
        tasks = SCRIPT.split('[Tasks]', 1)[1].split('[Files]', 1)[0]
        self.assertIn('Name: "desktopicon"', tasks)
        self.assertIn('Name: "startup"', tasks)
        self.assertNotIn('unchecked', tasks)

    def test_upgrade_uses_live_preferences(self):
        self.assertIn('UsePreviousTasks=no', SCRIPT)
        self.assertIn("RegValueExists(HKCU, RunKey, RunName)", SCRIPT)
        self.assertIn(r"FileExists(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk'))", SCRIPT)
        self.assertIn('WizardSelectTasks(Tasks)', SCRIPT)
        self.assertIn("Tasks := '!desktopicon'", SCRIPT)
        self.assertIn("Tasks := Tasks + ',!startup'", SCRIPT)

    def test_explicit_tasks_override_defaults(self):
        self.assertIn('if ExplicitTasks() then Exit;', SCRIPT)
        for option in ('/TASKS=', '/MERGETASKS=', '/LOADINF='):
            self.assertIn(option, SCRIPT)

    def test_launch_remains_optional(self):
        run = SCRIPT.split('[Run]', 1)[1].split('[Code]', 1)[0]
        self.assertIn('postinstall', run)
        self.assertNotIn('unchecked', run)
        self.assertIn('skipifsilent', run)

    def test_install_lock(self):
        self.assertIn('AcquireInstallLock()', SCRIPT)
        self.assertIn('ReleaseInstallLock()', SCRIPT)
        self.assertIn('installation_active()', (ROOT/'src/monitor.pyw').read_text())

    def test_process_wait(self):
        self.assertIn('WaitForSingleObject(Process, 0)', SCRIPT)
        self.assertIn('QueryFullProcessImageNameW', SCRIPT)

    def test_shortcut_guard(self):
        self.assertIn("and DesktopAvailable() then", SCRIPT)
        self.assertIn("and DesktopOwned() then", SCRIPT)

    def test_rollback(self):
        self.assertIn('if StartupChanged and not Completed then', SCRIPT)
        self.assertIn('PreviousStartup', SCRIPT)

    def test_downgrade_guard(self):
        self.assertIn('if InstalledVersionNewer() then', SCRIPT)
        prepare = SCRIPT.split('function PrepareToInstall', 1)[1].split('procedure RemoveOwnedStartup', 1)[0]
        self.assertIn('Flags: ignoreversion', SCRIPT)
        self.assertIn("Result := 'A newer Mouse and Dock Monitor is installed. Downgrade is not supported.';", prepare)
        self.assertLess(prepare.index('if not AcquireInstallLock() then'), prepare.index('if InstalledVersionNewer() then'))
        self.assertIn(f'ComparePackedVersion(Installed, {PACKED_VERSION}) > 0', SCRIPT)

    def test_file_idle_guard(self):
        self.assertIn('and InstalledFileIdle() then', SCRIPT)

    def test_approval_detection(self):
        self.assertIn('if EffectiveStartup() then', SCRIPT)
        self.assertIn('RegQueryBinaryValue(HKCU, ApprovalKey', SCRIPT)

    def test_desktop_not_unconditionally_logged(self):
        icons = SCRIPT.split('[Icons]', 1)[1].split('[Run]', 1)[0]
        self.assertNotIn('{userdesktop}', icons)

    def test_binary_registry_types(self):
        self.assertIn('Approval: AnsiString;', SCRIPT)
        self.assertIn('PreviousApproval: AnsiString;', SCRIPT)

    def test_documented_copy_and_version_apis(self):
        self.assertNotIn('FileCopy(', SCRIPT)
        self.assertIn('CopyFile(', SCRIPT)
        self.assertIn(f'ComparePackedVersion(Installed, {PACKED_VERSION})', SCRIPT)

    def test_preferences_applied_after_initialization(self):
        self.assertIn('if CurPageID = wpSelectTasks then ApplyLivePreferences();', SCRIPT)
        self.assertIn('if PreferencesApplied then Exit;', SCRIPT)
        self.assertIn('ArchitecturesAllowed=x64os', SCRIPT)

    def test_exclusive_install_lock(self):
        self.assertIn('GetLastError() = 183', SCRIPT)
        self.assertIn('InstallHandle := 0;', SCRIPT)

    def test_unknown_version_rejected(self):
        self.assertIn('if not InstalledVersionReadable() then', SCRIPT)
        self.assertIn('Existing executable version is unreadable.', SCRIPT)

    def test_payload_integrity_before_preferences(self):
        post = SCRIPT.split('if CurStep = ssPostInstall then', 1)[1]
        self.assertLess(post.index('Installed executable checksum mismatch'), post.index('StartupChanged := True'))
        self.assertIn('{#PayloadSHA256}', post)

    def test_payload_rollback(self):
        self.assertIn('if PayloadSnapshot and not Completed then', SCRIPT)
        self.assertIn('CompareText(GetSHA256OfFile(Path), PreviousPayloadHash)', SCRIPT)
        self.assertIn('Installer rollback incomplete', SCRIPT)

    def test_uninstall_lock_short_circuits(self):
        uninstall = SCRIPT.split('function InitializeUninstall()', 1)[1].split('procedure CurUninstallStepChanged', 1)[0]
        self.assertIn('if Result then Result := StopMonitor();', uninstall)

    def test_failure_fixture_compile_only(self):
        self.assertIn("#ifdef TestPreferenceFailure", SCRIPT)
        self.assertIn("RaiseException('Injected preference configuration failure.');", SCRIPT)
        self.assertNotIn('/TestPreferenceFailure', SCRIPT)

    def test_postinstall_failure_exit_code(self):
        custom = SCRIPT.split('function GetCustomSetupExitCode()', 1)[1].split('function InitializeUninstall()', 1)[0]
        self.assertIn('if not Completed then', custom)
        self.assertIn('Result := 20;', custom)

    def test_failed_install_cannot_launch(self):
        run = SCRIPT.split('[Run]', 1)[1].split('[Code]', 1)[0]
        self.assertIn('Check: InstallationCompleted', run)
        guard = SCRIPT.split('function InstallationCompleted()', 1)[1].split('function GetCustomSetupExitCode()', 1)[0]
        self.assertIn('Result := Completed;', guard)

    def test_shutdown_requires_installed_path(self):
        self.assertIn("if not PathSame(Image, ExpandConstant('{app}\\RazerDockMonitor.exe')) then", SCRIPT)

    def test_start_menu_ownership(self):
        icons = SCRIPT.split('[Icons]',1)[1].split('[Run]',1)[0]
        self.assertNotIn('Filename:',icons)
        self.assertIn('if not FileExists(Path) or StartMenuOwned() then',SCRIPT)
        self.assertIn('if StartMenuOwned() then',SCRIPT)
        self.assertIn('if HadStartMenu then',SCRIPT)
