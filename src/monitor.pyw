"""Native Windows tray monitor, v0.8.0."""
import ctypes as c
from ctypes import wintypes as w
import threading, time, sys
from shutdown import stop_worker, Cancellation, CancellableTransport
import traceback
import tkinter as tk
import windows_tray as tray_ui
from lifecycle import installation_active, Instance, SETTINGS, ACTIVATE, TRAY, UPDATE
import hardware as h
import settings as cfg
from controller import Controller, State
from tray_pixels import refresh_needed, BatteryAlerts, tooltip
from windows_events import Requests, relevant_device
import logging, logging.handlers, queue
alerts = BatteryAlerts()
config=None; preview_lock=threading.Lock(); preview_value=None; restore_done=threading.Event(); requests=queue.Queue(); state=State(); settings_open=False
logger=logging.getLogger("monitor"); logger.setLevel(logging.INFO)
logger.addHandler(logging.NullHandler())
def configure_log():
    new=None
    if config['logging']:
        cfg.ROOT.mkdir(parents=True,exist_ok=True)
        new=logging.handlers.RotatingFileHandler(cfg.ROOT/'monitor.log',maxBytes=262144,backupCount=1)
    for handler in logger.handlers[:]:
        if not isinstance(handler,logging.NullHandler): logger.removeHandler(handler); handler.close()
    if new: logger.addHandler(new)
log_error=None


u=c.WinDLL('user32',use_last_error=True)
k=h.kernel
P=c.c_void_p
L=c.c_ssize_t
W=c.c_size_t
bind=h.bind
PROC=c.WINFUNCTYPE(L,P,w.UINT,W,L)
class WC(c.Structure):
    _fields_=[('style',w.UINT),('proc',PROC),('clsExtra',c.c_int),('wndExtra',c.c_int),('instance',P),('icon',P),('cursor',P),('background',P),('menu',w.LPCWSTR),('name',w.LPCWSTR)]
post=bind(u,'PostMessageW',w.BOOL,P,w.UINT,W,L)
instance=bind(k,'GetModuleHandleW',P,w.LPCWSTR)(None)
stop=threading.Event(); hwnd=None; menu_open=False; closing=False; settings_root=None; device_registration=None
ui_root=None; settings_requested=False
name='RazerDockMonitor'
icon_preview = None

def update_icon():
    tray_ui.update_icon(state,icon_preview or config['icon'])

def preview_icon(style):
    global icon_preview
    if style != icon_preview:
        icon_preview = style
        if not closing:
            update_icon()

from startup import startup_enabled, toggle_startup, save_transaction, repair_startup
def publish(value):
    if not stop.is_set() and not post(hwnd,UPDATE,0,0):
        logger.warning('Unable to post tray update')
def set_preview(value):
    global preview_value
    with preview_lock: preview_value=None if closing else value

def worker():
    global state
    controller=Controller(CancellableTransport(h,stop),logger,lambda:time.strftime('%Y-%m-%d %H:%M:%S'))
    preview=None; pending=Requests()
    while not stop.is_set():
        with preview_lock: current,preview=config,preview_value
        try:
            events=[]
            while True:
                try: events.append(requests.get_nowait())
                except queue.Empty: break
            forced,invalidate=pending.consume(events,time.monotonic())
            old=state
            def fresh():
                with preview_lock:
                    return current is config and preview is preview_value
            state=controller.step(time.monotonic(),current,preview,forced,invalidate,fresh)
            if closing and preview is None and fresh(): restore_done.set()
            if state.status!=old.status: logger.info('%s',state.status)
            if state!=old or forced: publish(state.status)
            if state.status.startswith('Waiting to reconnect'): stop.wait(current['reconnect'])
        except InterruptedError:
            break
        except Exception as exc:
            logger.exception('Unexpected monitoring failure')
            controller.reset()
            controller.state=State(updated=state.updated,status='Monitoring error: '+str(exc))
            state=controller.state
            publish(state.status)
            stop.wait(current['reconnect'])
        stop.wait(.05 if preview is not None else .25)

create_menu=bind(u,'CreatePopupMenu',P)
append=bind(u,'AppendMenuW',w.BOOL,P,w.UINT,W,w.LPCWSTR)
track=bind(u,'TrackPopupMenu',w.UINT,P,w.UINT,c.c_int,c.c_int,c.c_int,P,P)
destroy_menu=bind(u,'DestroyMenu',w.BOOL,P)
foreground=bind(u,'SetForegroundWindow',w.BOOL,P)
getcursor=bind(u,'GetCursorPos',w.BOOL,c.POINTER(w.POINT))
messagebox=bind(u,'MessageBoxW',c.c_int,P,w.LPCWSTR,w.LPCWSTR,w.UINT)
def menu():
    snapshot=state; updated=snapshot.updated
    m=create_menu()
    if not m: raise c.WinError(c.get_last_error())
    try:
        append(m,1,0,tooltip(snapshot) or 'Battery unavailable'); append(m,1,0,'Last successful read: '+updated); append(m,0x800,0,None)
        try: startup_flags=8 if startup_enabled() else 0
        except OSError:
            logger.exception('Startup registry unavailable'); startup_flags=1
        append(m,0,1,'Refresh battery'); append(m,1 if settings_open else startup_flags,2,'Start with Windows'); append(m,0,4,'Settings'); append(m,0,3,'Exit')
        pt=w.POINT(); getcursor(c.byref(pt)); foreground(hwnd)
        choice=track(m,0x102,pt.x,pt.y,0,hwnd,None); post(hwnd,0,0,0)
        if choice==1: requests.put('refresh')
        elif choice==2:
            try: toggle_startup()
            except OSError as exc: messagebox(hwnd,str(exc),'Startup setting failed',0x10)
        elif choice==4: post(hwnd,SETTINGS,0,0)
        elif choice==3: post(hwnd,0x10,0,0)
    finally: destroy_menu(m)
def open_settings():
    global settings_open,settings_root
    if closing: return
    if settings_open:
        if settings_root is not None:
            target=settings_root.grab_current() or settings_root
            target.deiconify(); target.lift(); target.focus_force()
        return
    try: initial_startup=startup_enabled()
    except OSError as exc:
        messagebox(hwnd,str(exc),'Settings error',0x10); return
    settings_open=True
    def apply(d,auto):
        nonlocal initial_startup
        global config,preview_value
        save_transaction(d,auto if auto!=initial_startup else None,cfg.save)
        initial_startup = auto
        with preview_lock: config=d; preview_value=None
        try: configure_log()
        except OSError as exc: messagebox(hwnd,str(exc),'Settings saved; logging unavailable',0x10)
        requests.put('refresh'); post(hwnd,UPDATE,0,0)
    def set_root(root):
        global settings_root
        settings_root=root
    def finished():
        global settings_open,settings_root
        set_preview(None); settings_open=False; settings_root=None
    try: cfg.dialog(config,initial_startup,apply,set_preview,lambda:set_preview(None),set_root,parent=ui_root,on_close=finished,snapshot=lambda:state,preview_icon=preview_icon,send_notice=tray_ui.show_notice)
    except Exception as exc:
        if settings_root is not None: settings_root.destroy()
        finished(); messagebox(hwnd,str(exc),'Settings error',0x10)

default=bind(u,'DefWindowProcW',L,P,w.UINT,W,L)
quitmsg=bind(u,'PostQuitMessage',None,c.c_int)
taskbar=bind(u,'RegisterWindowMessageW',w.UINT,w.LPCWSTR)('TaskbarCreated')
set_timer=bind(u,'SetTimer',W,P,W,w.UINT,P)
kill_timer=bind(u,'KillTimer',w.BOOL,P,W)
class DeviceFilter(c.Structure):
    _fields_=[('size',w.DWORD),('type',w.DWORD),('reserved',w.DWORD),('guid',h.GUID),('name',w.WCHAR)]
register_device=bind(u,'RegisterDeviceNotificationW',P,P,P,w.DWORD)
unregister_device=bind(u,'UnregisterDeviceNotification',w.BOOL,P)
def device_event(wp,lp):
    if wp not in (0x8000,0x8004) or not lp: return
    header=c.cast(lp,c.POINTER(w.DWORD))
    offset=DeviceFilter.name.offset
    size=header[0]
    if header[1]!=5 or size<offset+2 or size>65536: return
    path=c.wstring_at(lp+offset,(size-offset)//2).split('\\0',1)[0]
    if relevant_device(path): requests.put('device')

def handle_message(window,msg,wp,lp):
    global menu_open,closing,settings_requested
    if msg == TRAY and lp == 0x202:  # WM_LBUTTONUP
        if not menu_open and not closing:
            settings_requested = True
        return 0
    if msg == TRAY and lp == 0x205:  # WM_RBUTTONUP
        if not menu_open and not closing:
            menu_open=True
            try: menu()
            finally: menu_open=False
        return 0
    if msg==ACTIVATE:
        if closing: return 0
        return 1 if post(window,SETTINGS,0,0) else 0
    if msg==SETTINGS:
        settings_requested=True; return 0
    if msg==0x113 and wp==1:
        snapshot=state
        if refresh_needed(snapshot,tray_ui.tray_registered,tray_ui.pending) or tray_ui.health_due(): update_icon()
        if tray_ui.failure_since is not None and time.monotonic()-tray_ui.failure_since>15 and not tray_ui.warned:
            tray_ui.warned=True
            tray_ui.diagnostic('Windows tray icon unavailable for 15 seconds; recovery continues. Relaunch to open settings.')
        return 0
    if msg==0x219: device_event(wp,lp)
    if msg==0x218 and wp in (7,18): requests.put('resume')
    if msg==UPDATE:
        update_icon()
        if not closing and tray_ui.tray_registered:
            notice = alerts.check(state, config)
            if notice:
                tray_ui.show_notice(notice)
        return 0
    if msg==taskbar and taskbar:
        tray_ui.restart(state); return 0
    if msg==0x10:
        closing=True; set_preview(None)
        return 0
    if msg==2:
        kill_timer(window,1); stop.set(); quitmsg(0); return 0
    return default(window,msg,wp,lp)

@PROC
def wndproc(window,msg,wp,lp):
    try: return handle_message(window,msg,wp,lp)
    except Exception:
        logger.exception('Windows callback failed')
        return default(window,msg,wp,lp)
def record_error(message):
    try:
        cfg.ROOT.mkdir(parents=True,exist_ok=True)
        path=cfg.ROOT/'errors.log'
        if path.exists() and path.stat().st_size>262144: path.unlink()
        with path.open('a',encoding='utf-8') as out: out.write(time.strftime('%Y-%m-%d %H:%M:%S')+' '+message+'\n')
    except OSError: pass

def ui_exception(kind,value,tb):
    record_error(''.join(traceback.format_exception(kind,value,tb)))
    messagebox(hwnd,str(value),'Settings error',0x10)

def main():
    global hwnd,device_registration,config,log_error,ui_root,settings_requested,closing
    config=cfg.load()
    try: configure_log()
    except OSError as exc: log_error=str(exc)
    t=None; worker_started=False; timer_started=False; cancellation=None
    deadline=None; shutdown_notice=None; restore_deadline=None
    destroy_window=bind(u,'DestroyWindow',w.BOOL,P)
    def pump():
        nonlocal cancellation,deadline,shutdown_notice,restore_deadline
        global settings_requested,closing
        try:
            if closing:
                if cancellation is None:
                    if restore_deadline is None: restore_deadline=time.monotonic()+1.5
                    if not restore_done.is_set() and time.monotonic()<restore_deadline:
                        ui_root.after(50,pump); return
                    stop.set()
                    cancellation=Cancellation(t,stop,logger)
                    deadline=time.monotonic()+5
                if cancellation.tick():
                    ui_root.quit(); return
                if time.monotonic()>=deadline and shutdown_notice is None:
                    shutdown_notice=tk.Toplevel(ui_root)
                    shutdown_notice.title('Mouse and Dock Monitor shutdown')
                    tk.Label(shutdown_notice,text='Waiting for Windows HID driver. Cancellation is still being attempted.',wraplength=360).pack(padx=16,pady=16)
                    tk.Button(shutdown_notice,text='Keep waiting',command=shutdown_notice.withdraw).pack(pady=8)
                    shutdown_notice.protocol('WM_DELETE_WINDOW',shutdown_notice.withdraw)
            elif settings_requested and not menu_open:
                settings_requested=False
                open_settings()
        except Exception:
            record_error(traceback.format_exc())
        ui_root.after(100 if closing else 25,pump)
    try:
        wc=WC(); wc.proc=wndproc; wc.instance=instance; wc.name='RazerDockMonitorWindow'
        if not bind(u,'RegisterClassW',w.WORD,c.POINTER(WC))(c.byref(wc)): raise c.WinError(c.get_last_error())
        hwnd=bind(u,'CreateWindowExW',P,w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD,c.c_int,c.c_int,c.c_int,c.c_int,P,P,P,P)(0,wc.name,name,0,0,0,0,0,None,None,instance,None)
        if not hwnd: raise c.WinError(c.get_last_error())
        filt=DeviceFilter(); filt.size=c.sizeof(filt); filt.type=5; h.getguid(c.byref(filt.guid))
        device_registration=register_device(hwnd,c.byref(filt),0)
        if not device_registration: logger.warning('HID notification registration failed; polling remains active')
        try:
            repair_startup()
        except OSError as exc: messagebox(hwnd,str(exc),'Startup repair failed',0x10)
        if log_error: messagebox(hwnd,log_error,'Diagnostic logging unavailable',0x10)
        tray_ui.attach(hwnd)
        update_icon()
        if not set_timer(hwnd,1,100,None): raise c.WinError(c.get_last_error())
        timer_started=True
        ui_root=tk.Tk(); ui_root.withdraw()
        ui_root.report_callback_exception=ui_exception
        t=threading.Thread(target=worker,daemon=False); t.start(); worker_started=True
        ui_root.after(0,pump)
        ui_root.mainloop()
    finally:
        closing=True; stop.set()
        if cancellation: cancellation.close()
        # Keep instance ownership until the worker has actually stopped.
        try:
            if worker_started and t.is_alive(): stop_worker(t,stop,logger)
        finally:
            for cleanup in (
                lambda: kill_timer(hwnd,1) if timer_started else None,
                lambda: ui_root.destroy() if ui_root is not None else None,
                lambda: tray_ui.close(state) if hwnd else None,
                lambda: unregister_device(device_registration) if device_registration else None,
                lambda: destroy_window(hwnd) if hwnd else None,
            ):
                try: cleanup()
                except Exception: record_error(traceback.format_exc())
def smoke_test():
    # No hardware access, startup writes or instance activation.
    root=tk.Tk()
    try:
        root.withdraw()
        root.update_idletasks()
        from tray_pixels import render_pixels, tooltip
        assert len(render_pixels(State(battery=50,rgb=(0,255,0)),'battery',0))==4096
        assert tooltip(State(battery=50))=='Remaining Battery: 50%'
        window = cfg.dialog(cfg.DEFAULT, False, lambda *_: None, lambda _: None,
                            lambda: None, parent=root)
        window.update_idletasks()
        window.destroy()
        if '--tray-smoke-test' in sys.argv:
            # Unique window identity avoids touching a running monitor's icon.
            tray_ui.stable_guid=h.GUID.from_buffer_copy(__import__('uuid').uuid4().bytes_le)
            root.update()
            tray_ui.attach(root.winfo_id())
            try:
                tray_ui.update_icon(State(battery=50,rgb=(0,255,0)),'battery')
                if not tray_ui.tray_registered: raise RuntimeError('Tray smoke test registration failed')
                tray_ui.update_icon(State(battery=51,rgb=(0,255,0)),'battery')
                if not tray_ui.tray_registered: raise RuntimeError('Tray smoke test update failed')
            finally: tray_ui.close(State())
    finally:
        root.destroy()

if __name__=='__main__':
    if '--smoke-test' in sys.argv or '--tray-smoke-test' in sys.argv:
        try: smoke_test()
        except Exception:
            record_error(traceback.format_exc())
            sys.exit(1)
        sys.exit(0)
    guard=None
    try:
        if installation_active(): sys.exit(0)
        guard=Instance()
        if installation_active(): sys.exit(0)
        if not guard.primary and '--startup' not in sys.argv:
            if not guard.activate():
                guard.close()
                guard=Instance()
                if not guard.primary:
                    messagebox(None,'Monitor is already running but did not acknowledge activation.','Mouse and Dock Monitor',0x30)
        if guard.primary and not installation_active(): main()
    except Exception as exc:
        record_error(traceback.format_exc())
        messagebox(None,str(exc),'Mouse and Dock Monitor error',0x10)
    finally:
        if guard: guard.close()
