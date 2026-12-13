#define AppVersion "0.8.0"
#ifndef PayloadSHA256
  #error PayloadSHA256 must be supplied by installer.ps1
#endif
[Setup]
AppId=RazerDockMonitor
AppName=Mouse and Dock Monitor
AppVersion={#AppVersion}
VersionInfoVersion={#AppVersion}.0
VersionInfoTextVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\RazerDockMonitor
DisableDirPage=yes
UsePreviousAppDir=yes
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64os
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=MouseAndDockMonitorSetup
SetupIconFile=app.ico
UninstallDisplayIcon={app}\RazerDockMonitor.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=no
RestartApplications=no
UsePreviousTasks=no
SetupLogging=yes
SetupMutex=Local\RazerDockMonitorSetup

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"
Name: "startup"; Description: "Automatically start Mouse and Dock Monitor with Windows"

[Files]
Source: "..\dist\NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\dist\MouseAndDockMonitor.exe"; DestName: "RazerDockMonitor.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Start Menu shortcut managed with ownership checks in code.

[Run]
Filename: "{app}\RazerDockMonitor.exe"; Description: "Launch Mouse and Dock Monitor"; Flags: nowait postinstall skipifsilent; Check: InstallationCompleted; BeforeInstall: ReleaseInstallLock

[Code]
const
  RunKey = 'Software\Microsoft\Windows\CurrentVersion\Run';
  RunName = 'RazerDockMonitor';
  ApprovalKey = 'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run';
  MonitorMutex = 'Local\RazerDockMonitor';
  InstallMutex = 'Local\RazerDockMonitorInstall';
var
  InstallHandle: THandle;
  PreviousStartup: String;
  HadStartup: Boolean;
  StartupChanged: Boolean;
  Completed: Boolean;
  PreferencesApplied: Boolean;
  HadApproval, HadDesktop, HadStartMenu: Boolean;
  StartMenuBackup, StartMenuHash, DesktopHash, StopReason: String;
  PreviousApproval: AnsiString;
  DesktopBackup: String;
  PayloadBackup, PreviousPayloadHash: String;
  PayloadSnapshot, HadPayload: Boolean;

function FindWindowW(ClassName, WindowName: String): HWND;
  external 'FindWindowW@user32.dll stdcall';
function PostMessageW(Wnd: HWND; Msg: LongWord; WParam: WPARAM; LParam: LPARAM): BOOL;
  external 'PostMessageW@user32.dll stdcall';

function CreateMutexW(Attributes: NativeUInt; InitialOwner: BOOL; Name: String): THandle;
  external 'CreateMutexW@kernel32.dll stdcall';
function CloseHandle(Handle: THandle): BOOL;
  external 'CloseHandle@kernel32.dll stdcall';
function GetWindowThreadProcessId(Wnd: HWND; var PID: LongWord): LongWord;
  external 'GetWindowThreadProcessId@user32.dll stdcall';
function OpenProcess(Access: LongWord; Inherit: BOOL; PID: LongWord): THandle;
  external 'OpenProcess@kernel32.dll stdcall';
function WaitForSingleObject(Handle: THandle; Timeout: LongWord): LongWord;
  external 'WaitForSingleObject@kernel32.dll stdcall';
function QueryFullProcessImageNameW(Handle: THandle; Flags: LongWord; Buffer: String; var Size: LongWord): BOOL;
  external 'QueryFullProcessImageNameW@kernel32.dll stdcall';

function GetLastError(): LongWord;
  external 'GetLastError@kernel32.dll stdcall';

function AcquireInstallLock(): Boolean;
begin
  if InstallHandle <> 0 then
  begin
    Result := True;
    Exit;
  end;
  InstallHandle := CreateMutexW(0, False, InstallMutex);
  if (InstallHandle <> 0) and (GetLastError() = 183) then
  begin
    CloseHandle(InstallHandle);
    InstallHandle := 0;
  end;
  Result := InstallHandle <> 0;
end;

procedure ReleaseInstallLock();
begin
  if InstallHandle <> 0 then
  begin
    CloseHandle(InstallHandle);
    InstallHandle := 0;
  end;
end;

function InstalledFileIdle(): Boolean;
var
  F: TFileStream;
  Path: String;
begin
  Path := ExpandConstant('{app}\RazerDockMonitor.exe');
  Result := not FileExists(Path);
  if Result then Exit;
  try
    F := TFileStream.Create(Path, fmOpenReadWrite or fmShareExclusive);
    F.Free;
    Result := True;
  except
    Result := False;
  end;
end;

function StopMonitor(): Boolean;
var
  I: Integer;
  Wnd: HWND;
  PID, Size: LongWord;
  Process: THandle;
  Image: String;
begin
  Result := False;
  Process := 0;
  StopReason := 'Monitor shutdown timed out. Close it and retry.';
  try
    for I := 1 to 120 do
    begin
      if not CheckForMutexes(MonitorMutex) then
      begin
        if ((Process = 0) or (WaitForSingleObject(Process, 0) = 0)) and InstalledFileIdle() then
        begin
          Result := True;
          Exit;
        end;
      end;
      if Process = 0 then
      begin
        Wnd := FindWindowW('RazerDockMonitorWindow', 'RazerDockMonitor');
        if Wnd <> 0 then
        begin
          PID := 0;
          GetWindowThreadProcessId(Wnd, PID);
          Process := OpenProcess($00101000, False, PID);
          if Process = 0 then Exit;
          Size := 32768;
          SetLength(Image, Size);
          if not QueryFullProcessImageNameW(Process, 0, Image, Size) then Exit;
          SetLength(Image, Size);
          if not PathSame(Image, ExpandConstant('{app}\RazerDockMonitor.exe')) then
          begin
            StopReason := 'Monitor process path does not match installed executable; close manually.';
            Log(StopReason);
            Exit;
          end;
          if not PostMessageW(Wnd, $0010, 0, 0) then Exit;
        end;
      end;
      Sleep(250);
    end;
  finally
    if Process <> 0 then CloseHandle(Process);
  end;
end;

function InstalledStartup(): String;
begin
  Result := '"' + ExpandConstant('{app}\RazerDockMonitor.exe') + '" --startup';
end;

function ShortcutOwned(Path: String): Boolean;
var
  Shell, Link: Variant;
  Target: String;
begin
  Result := False;
  if not FileExists(Path) then Exit;
  try
    Shell := CreateOleObject('WScript.Shell');
    Link := Shell.CreateShortcut(Path);
    Target := Link.TargetPath;
    Result := PathSame(Target, ExpandConstant('{app}\RazerDockMonitor.exe'));
  except
    Log('Unable to inspect shortcut: ' + Path);
  end;
end;

function DesktopOwned(): Boolean;
begin
  Result := ShortcutOwned(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk'));
end;

function StartMenuOwned(): Boolean;
begin
  Result := ShortcutOwned(ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk'));
end;

procedure ConfigureStartMenu();
var
  Path: String;
begin
  Path := ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk');
  if not FileExists(Path) or StartMenuOwned() then
    CreateShellLink(Path, 'Mouse and Dock Monitor', ExpandConstant('{app}\RazerDockMonitor.exe'), '', ExpandConstant('{app}'), '', 0, SW_SHOWNORMAL)
  else Log('Preserving unrelated Start Menu shortcut.');
end;

function DesktopAvailable(): Boolean;
begin
  Result := not FileExists(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk')) or DesktopOwned();
  if not Result then Log('Preserving existing desktop shortcut with different target');
end;

function StartupOwned(): Boolean;
var
  Existing, Expected: String;
begin
  Result := False;
  if not RegQueryStringValue(HKCU, RunKey, RunName, Existing) then Exit;
  Expected := ExpandConstant('{app}\RazerDockMonitor.exe');
  Result := (CompareText(Trim(Existing), '"' + Expected + '" --startup') = 0) or
            (CompareText(Trim(Existing), Expected + ' --startup') = 0);
end;

function StartupRecognized(): Boolean;
var
  Existing, Suffix, Target: String;
begin
  Result := not RegValueExists(HKCU, RunKey, RunName);
  if Result then Exit;
  if not RegQueryStringValue(HKCU, RunKey, RunName, Existing) then Exit;
  Existing := Trim(Existing);
  Suffix := ' --startup';
  if CompareText(Copy(Existing, Length(Existing)-Length(Suffix)+1, Length(Suffix)), Suffix) <> 0 then Exit;
  Target := Trim(Copy(Existing, 1, Length(Existing)-Length(Suffix)));
  if (Length(Target)>1) and (Target[1]='"') and (Target[Length(Target)]='"') then
    Target := Copy(Target, 2, Length(Target)-2);
  Result := (Length(Target)>3) and (Target[2]=':') and (Target[3]='\') and
    ((CompareText(ExtractFileName(Target), 'RazerDockMonitor.exe')=0) or
     (CompareText(ExtractFileName(Target), 'MouseAndDockMonitor.exe')=0));
end;

function EffectiveStartup(): Boolean;
var
  Approval: AnsiString;
begin
  Result := RegValueExists(HKCU, RunKey, RunName);
  if Result and RegValueExists(HKCU, ApprovalKey, RunName) then
  begin
    Result := False;
    if RegQueryBinaryValue(HKCU, ApprovalKey, RunName, Approval) then
      if Length(Approval) > 0 then
        Result := (Ord(Approval[1]) = 2) or (Ord(Approval[1]) = 6);
  end;
end;

function ExplicitTasks(): Boolean;
var
  I: Integer;
  Arg: String;
begin
  Result := True;
  for I := 1 to ParamCount do
  begin
    Arg := Uppercase(ParamStr(I));
    if (Pos('/TASKS=', Arg) = 1) or
       (Pos('/LOADINF=', Arg) = 1) then Exit;
  end;
  Result := False;
end;

procedure ApplyLivePreferences();
var
  Tasks, Arg: String;
  I: Integer;
begin
  { Fresh installs retain both checked defaults. Existing installations
    use live preferences rather than historical setup task selections.
    Explicit command line task selections take precedence. }
  if PreferencesApplied then Exit;
  PreferencesApplied := True;
  if ExplicitTasks() then Exit;
  if FileExists(AddBackslash(WizardDirValue()) + 'RazerDockMonitor.exe') or
     RegKeyExists(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Uninstall\RazerDockMonitor_is1') then
  begin
    Tasks := '!desktopicon';
    if FileExists(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk')) or
       ShortcutOwned(ExpandConstant('{userdesktop}\Razer Dock Monitor.lnk')) then
      Tasks := 'desktopicon';
    if EffectiveStartup() then
    begin
      Tasks := Tasks + ',startup';
    end
    else Tasks := Tasks + ',!startup';
    Log('Detected upgrade preferences: ' + Tasks);
    WizardSelectTasks(Tasks);
    for I := 1 to ParamCount do
    begin
      Arg := ParamStr(I);
      if Pos('/MERGETASKS=', Uppercase(Arg)) = 1 then
        WizardSelectTasks(Copy(Arg, 13, Length(Arg)));
    end;
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpSelectTasks then ApplyLivePreferences();
end;

function InstalledVersionReadable(): Boolean;
var
  Installed: Int64;
begin
  Result := GetPackedVersion(ExpandConstant('{app}\RazerDockMonitor.exe'), Installed);
end;

function InstalledVersionNewer(): Boolean;
var
  Installed: Int64;
begin
  Result := False;
  if GetPackedVersion(ExpandConstant('{app}\RazerDockMonitor.exe'), Installed) then
    Result := ComparePackedVersion(Installed, PackVersionComponents(0, 8, 0, 0)) > 0;
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  InstalledRuntime: Cardinal;
begin
  if not RegQueryDWordValue(HKLM64, 'SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64', 'Installed', InstalledRuntime) or (InstalledRuntime <> 1) then
  begin
    Result := 'Install or repair the Microsoft Visual C++ x64 Redistributable from https://aka.ms/vs/17/release/vc_redist.x64.exe and run Setup again.';
    Exit;
  end;
  Result := '';
  { Silent setup may skip the task page. Apply after built-in task initialization. }
  ApplyLivePreferences();
  Log('Final selected tasks: ' + WizardSelectedTasks(False));
  if not AcquireInstallLock() then
  begin
    Result := 'Unable to acquire installation lock.';
    Exit;
  end;
  if FileExists(ExpandConstant('{app}\RazerDockMonitor.exe')) then
  begin
    if not InstalledVersionReadable() then
    begin
      Result := 'Existing executable version is unreadable. Preserve or move the executable manually before retrying.';
      ReleaseInstallLock();
      Exit;
    end;
    if InstalledVersionNewer() then
    begin
      Result := 'A newer Mouse and Dock Monitor is installed. Downgrade is not supported.';
      ReleaseInstallLock();
      Exit;
    end;
  end;
  if RegValueExists(HKCU, RunKey, RunName) and not RegQueryStringValue(HKCU, RunKey, RunName, PreviousStartup) then
    Result := 'Existing startup registration has an unsupported registry type.'
  else if RegValueExists(HKCU, ApprovalKey, RunName) and not RegQueryBinaryValue(HKCU, ApprovalKey, RunName, PreviousApproval) then
    Result := 'Existing startup approval has an unsupported registry type.'
  else if not StopMonitor() then
    Result := StopReason;
  if Result <> '' then ReleaseInstallLock();
end;

procedure RemoveOwnedStartup();
var
  Existing: String;
begin
  if RegQueryStringValue(HKCU, RunKey, RunName, Existing) then
    if StartupOwned() then
      if not RegDeleteValue(HKCU, RunKey, RunName) then
        RaiseException('Unable to remove monitor startup registration.')
      else if RegValueExists(HKCU, ApprovalKey, RunName) then
        if not RegDeleteValue(HKCU, ApprovalKey, RunName) then RaiseException('Unable to remove startup approval.');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
  begin
    PayloadBackup := ExpandConstant('{tmp}\payload-backup.exe');
    HadPayload := FileExists(ExpandConstant('{app}\RazerDockMonitor.exe'));
    if HadPayload then
    begin
      PreviousPayloadHash := GetSHA256OfFile(ExpandConstant('{app}\RazerDockMonitor.exe'));
      if not CopyFile(ExpandConstant('{app}\RazerDockMonitor.exe'), PayloadBackup, False) then
        RaiseException('Unable to back up installed executable.');
      if CompareText(GetSHA256OfFile(PayloadBackup), PreviousPayloadHash) <> 0 then
        RaiseException('Executable backup checksum mismatch.');
    end;
    PayloadSnapshot := True;
    HadStartup := RegQueryStringValue(HKCU, RunKey, RunName, PreviousStartup);
    HadApproval := RegQueryBinaryValue(HKCU, ApprovalKey, RunName, PreviousApproval);
    HadStartMenu := StartMenuOwned();
    StartMenuBackup := ExpandConstant('{tmp}\startmenu-backup.lnk');
    if HadStartMenu then
    begin
      StartMenuHash := GetSHA256OfFile(ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk'));
      if not CopyFile(ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk'), StartMenuBackup, False) then
        RaiseException('Unable to back up Start Menu shortcut.');
      if CompareText(GetSHA256OfFile(StartMenuBackup), StartMenuHash) <> 0 then RaiseException('Start Menu backup checksum mismatch.');
    end;
    HadDesktop := DesktopOwned();
    DesktopBackup := ExpandConstant('{tmp}\desktop-backup.lnk');
    if HadDesktop then
    begin
      DesktopHash := GetSHA256OfFile(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk'));
      if not CopyFile(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk'), DesktopBackup, False) then
        RaiseException('Unable to back up desktop shortcut.');
      if CompareText(GetSHA256OfFile(DesktopBackup), DesktopHash) <> 0 then RaiseException('Desktop backup checksum mismatch.');
    end;
  end;
  if CurStep = ssPostInstall then
  begin
    if CompareText(GetSHA256OfFile(ExpandConstant('{app}\RazerDockMonitor.exe')), '{#PayloadSHA256}') <> 0 then
      RaiseException('Installed executable checksum mismatch.');
    Log('Installed payload SHA256 verified.');
    StartupChanged := True;
    if not StartupRecognized() then Log('Preserving unrelated startup registration.')
    else if WizardIsTaskSelected('startup') then
    begin
      if not RegWriteStringValue(HKCU, RunKey, RunName, InstalledStartup()) then
        RaiseException('Unable to configure monitor startup.');
      if RegValueExists(HKCU, ApprovalKey, RunName) then
        if not RegDeleteValue(HKCU, ApprovalKey, RunName) then
          RaiseException('Unable to enable Windows startup approval.');
    end
    else
    begin
      if RegValueExists(HKCU, RunKey, RunName) then
        if not RegDeleteValue(HKCU, RunKey, RunName) then
          RaiseException('Unable to disable monitor startup.');
    end;
    if not WizardIsTaskSelected('desktopicon') and DesktopOwned() then
      if not DeleteFile(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk')) then
        RaiseException('Unable to remove desktop shortcut.');
    if WizardIsTaskSelected('desktopicon') and DesktopAvailable() then
      CreateShellLink(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk'), 'Mouse and Dock Monitor', ExpandConstant('{app}\RazerDockMonitor.exe'), '', ExpandConstant('{app}'), '', 0, SW_SHOWNORMAL);
    ConfigureStartMenu();
    if not FileExists(ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk')) then RaiseException('Start Menu shortcut missing.');
    if WizardIsTaskSelected('desktopicon') and not FileExists(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk')) then RaiseException('Desktop shortcut missing.');
#ifdef TestPreferenceFailure
    RaiseException('Injected preference configuration failure.');
#endif
    Completed := True;
    { Retire only legacy shortcuts targeting this installation after success. }
    if ShortcutOwned(ExpandConstant('{userdesktop}\Razer Dock Monitor.lnk')) then
      if not WizardIsTaskSelected('desktopicon') or DesktopOwned() then
        DeleteFile(ExpandConstant('{userdesktop}\Razer Dock Monitor.lnk'));
    if StartMenuOwned() and ShortcutOwned(ExpandConstant('{userprograms}\Razer Dock Monitor.lnk')) then
      DeleteFile(ExpandConstant('{userprograms}\Razer Dock Monitor.lnk'));
  end;
end;

function InstallationCompleted(): Boolean;
begin
  Result := Completed;
end;

function GetCustomSetupExitCode(): Integer;
begin
  Result := 0;
  if not Completed then
  begin
    Result := 20;
    Log('Installation did not complete application configuration; returning failure exit code 20.');
  end;
end;

function InitializeUninstall(): Boolean;
begin
  Result := AcquireInstallLock();
  if Result then Result := StopMonitor();
  if not Result then Log('Uninstall lifecycle lock or shutdown rejected.');
  if not Result then
  begin
    ReleaseInstallLock();
    SuppressibleMsgBox('Close Mouse and Dock Monitor and retry uninstall.', mbError, MB_OK, IDOK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RemoveOwnedStartup();
    if StartMenuOwned() then
      if not DeleteFile(ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk')) then
        RaiseException('Unable to remove Start Menu shortcut.');
    if DesktopOwned() then
      if not DeleteFile(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk')) then
        RaiseException('Unable to remove desktop shortcut.');
  end;
end;

procedure DeinitializeSetup();
var
  Failed: Boolean;
  Path: String;
begin
  Failed := False;
  if StartupChanged and not Completed then
  begin
    if HadStartup then
      Failed := not RegWriteStringValue(HKCU, RunKey, RunName, PreviousStartup) or Failed
    else if RegValueExists(HKCU, RunKey, RunName) then
      Failed := not RegDeleteValue(HKCU, RunKey, RunName) or Failed;
    if HadApproval then
      Failed := not RegWriteBinaryValue(HKCU, ApprovalKey, RunName, PreviousApproval) or Failed
    else if RegValueExists(HKCU, ApprovalKey, RunName) then
      Failed := not RegDeleteValue(HKCU, ApprovalKey, RunName) or Failed;
    if HadStartMenu then
      Failed := not CopyFile(StartMenuBackup, ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk'), False) or Failed
    else if StartMenuOwned() then
      Failed := not DeleteFile(ExpandConstant('{userprograms}\Mouse and Dock Monitor.lnk')) or Failed;
    if HadDesktop then
      Failed := not CopyFile(DesktopBackup, ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk'), False) or Failed
    else if DesktopOwned() then
      Failed := not DeleteFile(ExpandConstant('{userdesktop}\Mouse and Dock Monitor.lnk')) or Failed;
  end;
  try
    if PayloadSnapshot and not Completed then
    begin
      Path := ExpandConstant('{app}\RazerDockMonitor.exe');
      if HadPayload then
      begin
        if not CopyFile(PayloadBackup, Path, False) then Failed := True
        else if CompareText(GetSHA256OfFile(Path), PreviousPayloadHash) <> 0 then Failed := True;
      end
      else if FileExists(Path) then
        if not DeleteFile(Path) then Failed := True;
    end;
  except
    Failed := True;
    Log(GetExceptionMessage());
  end;
  if Failed then
  begin
    Log('Installer rollback incomplete; manual recovery required.');
    SuppressibleMsgBox('Installer rollback incomplete. Review the setup log before retrying.', mbError, MB_OK, IDOK);
  end;
  ReleaseInstallLock();
end;

procedure DeinitializeUninstall();
begin
  ReleaseInstallLock();
end;
