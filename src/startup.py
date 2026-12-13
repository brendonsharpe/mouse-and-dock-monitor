"""Per-user Windows startup registration."""
import sys, winreg
from pathlib import Path
runkey=r'Software\Microsoft\Windows\CurrentVersion\Run'
name='RazerDockMonitor'
approvalkey=r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
def startup_command():
    import subprocess
    if getattr(sys,'frozen',False):
        if not Path(sys.executable).is_file(): raise OSError('Startup executable missing')
        return subprocess.list2cmdline([sys.executable,'--startup'])
    exe=Path(sys.executable).with_name('pythonw.exe')
    if not exe.is_file(): raise OSError('pythonw.exe missing')
    return subprocess.list2cmdline([str(exe),str(Path(__file__).with_name('monitor.pyw').resolve()),'--startup'])
def startup_entry():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,runkey) as key:
            return winreg.QueryValueEx(key,name)
    except FileNotFoundError: return None
def approval_entry():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,approvalkey) as key:
            return winreg.QueryValueEx(key,name)
    except FileNotFoundError: return None

def approval_enabled(entry):
    if entry is None: return True
    value,kind=entry
    return kind==winreg.REG_BINARY and isinstance(value,bytes) and len(value)>=1 and value[0] in (2,6)

def write_approval(entry):
    if entry is None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,approvalkey,0,winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key,name)
        except FileNotFoundError: pass
    else:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,approvalkey,0,winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key,name,0,entry[1],entry[0])

def registration_owned(entry):
    if entry is None: return True
    value,kind=entry
    if kind!=winreg.REG_SZ or not isinstance(value,str): return False
    import re
    match=re.fullmatch(r'(?:"([^"]+)"|([^"]+?))\s+--startup',value.strip(),re.I)
    if match:
        path=Path(match.group(1) or match.group(2))
        return path.is_absolute() and path.name.lower() in ('razerdockmonitor.exe', 'mouseanddockmonitor.exe')
    try: return value.casefold()==startup_command().casefold()
    except OSError: return False

def startup_enabled():
    return startup_entry() is not None and approval_enabled(approval_entry())
def write_startup(entry):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,runkey,0,winreg.KEY_SET_VALUE) as key:
        if entry is None:
            try: winreg.DeleteValue(key,name)
            except FileNotFoundError: pass
        else: winreg.SetValueEx(key,name,0,entry[1],entry[0])
def set_startup(enabled):
    save_transaction({},enabled,lambda _:None)
def toggle_startup():
    set_startup(not startup_enabled())

def desired_entry(enabled):
    return (startup_command(),winreg.REG_SZ) if enabled else None

def save_transaction(data, enabled, save):
    if enabled is None:
        save(data)
        return
    previous=startup_entry()
    if not registration_owned(previous):
        raise OSError('Unrelated startup registration; preserved without changes')
    approval=approval_entry()
    desired=previous if enabled and previous is not None else desired_entry(enabled)
    changed=previous!=desired
    approval_changed=enabled and not approval_enabled(approval)
    run_written=approval_written=False
    try:
        if changed:
            write_startup(desired)
            run_written=True
        if approval_changed:
            write_approval(None)
            approval_written=True
        save(data)
    except Exception as exc:
        failures=[]
        if run_written:
            try:
                if startup_entry()==desired: write_startup(previous)
                else: failures.append('startup registration changed externally')
            except OSError as rollback: failures.append(str(rollback))
        if approval_written:
            try:
                if approval_entry() is None: write_approval(approval)
                else: failures.append('startup approval changed externally')
            except OSError as rollback: failures.append(str(rollback))
        if failures:
            raise OSError(f'Settings save failed: {exc}; startup rollback failed: {"; ".join(failures)}') from exc
        raise


def repair_startup():
    # Never redirect an existing registration automatically. Explicit toggle
    # off/on is required to move startup ownership to this copy.
    return startup_entry()
