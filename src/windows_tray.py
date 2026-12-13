"""Windows shell tray and owned GDI icon resources."""
import ctypes as c
from ctypes import wintypes as w
import time, uuid, sys, os
import hardware as h
from tray_pixels import render_pixels, tooltip
from lifecycle import TRAY
import logging
log=logging.getLogger('monitor')
u=c.WinDLL('user32',use_last_error=True)
s=c.WinDLL('shell32',use_last_error=True)
P=c.c_void_p
bind=h.bind
hwnd=None
tray_registered=False
last_tray_attempt=0
pending=True
render_retry=0
failure_since=None
warned=False
submitted=None
identity='guid'
last_failure=None
recovering=False
last_health=0
failure_times={}

def health_due():
    return tray_registered and time.monotonic()-last_health>=30

class NID(c.Structure):
    _fields_=[('size',w.DWORD),('hwnd',P),('id',w.UINT),('flags',w.UINT),('callback',w.UINT),('icon',P),('tip',w.WCHAR*128),('state',w.DWORD),('stateMask',w.DWORD),('info',w.WCHAR*256),('version',w.UINT),('infoTitle',w.WCHAR*64),('infoFlags',w.DWORD),('guid',h.GUID),('balloonIcon',P)]
notify=bind(s,'Shell_NotifyIconW',w.BOOL,w.DWORD,c.POINTER(NID))
loadicon=bind(u,'LoadIconW',P,P,P)
icon=loadicon(None,P(32512))
# Create a 32-bit icon using a top-down BGRA bitmap and an AND mask.
gdi=c.WinDLL('gdi32',use_last_error=True)
class BI(c.Structure):
    _fields_=[('size',w.DWORD),('width',w.LONG),('height',w.LONG),('planes',w.WORD),('bits',w.WORD),('compression',w.DWORD),('image',w.DWORD),('x',w.LONG),('y',w.LONG),('used',w.DWORD),('important',w.DWORD)]
class II(c.Structure):
    _fields_=[('icon',w.BOOL),('x',w.DWORD),('y',w.DWORD),('mask',P),('color',P)]
create_dib=bind(gdi,'CreateDIBSection',P,P,c.POINTER(BI),w.UINT,c.POINTER(P),P,w.DWORD)
create_bitmap=bind(gdi,'CreateBitmap',P,c.c_int,c.c_int,w.UINT,w.UINT,P)
delete_object=bind(gdi,'DeleteObject',w.BOOL,P)
create_icon=bind(u,'CreateIconIndirect',P,c.POINTER(II)); destroy_icon=bind(u,'DestroyIcon',w.BOOL,P)
owned_icon=None
last_pixels=None
def tray_guid(frozen, executable=None):
    if not frozen:
        return uuid.UUID('ae690ec1-0832-49a4-99bd-5012df7803cd')
    # Windows associates GUID registrations with the executable path.
    path=os.path.normcase(os.path.abspath(executable or sys.executable))
    return uuid.uuid5(uuid.UUID('ba7d310a-45d0-4c42-8c15-f84319cb1c24'),path)

stable_guid=h.GUID.from_buffer_copy(tray_guid(getattr(sys,'frozen',False)).bytes_le)

def diagnostic(message):
    log.warning(message)
    try:
        from settings import ROOT
        ROOT.mkdir(parents=True,exist_ok=True)
        path=ROOT/'tray-errors.log'
        if path.exists() and path.stat().st_size>131072: path.unlink()
        with path.open('a',encoding='utf-8') as out:
            out.write(time.strftime('%Y-%m-%d %H:%M:%S')+' '+message+'\n')
    except OSError: pass

def shell_call(action,n,mode):
    global last_failure
    n.flags=7|(0x20 if mode=='guid' else 0)
    c.set_last_error(0)
    ok=bool(notify(action,c.byref(n)))
    if not ok:
        error=c.get_last_error()
        detail=f'Shell_NotifyIcon action={action} identity={mode} error={error} hwnd={n.hwnd} executable={sys.executable}'
        now=time.monotonic()
        if detail not in failure_times or now-failure_times[detail]>=60:
            diagnostic(detail)
            if len(failure_times)>=64: failure_times.clear()
            failure_times[detail]=now
        last_failure=detail
    return ok

def update_icon(snapshot,style):
    global icon,owned_icon,last_pixels,pending,render_retry,failure_since
    pending=True
    if time.monotonic()<render_retry: return
    render_retry=time.monotonic()+1
    n=32; pixels=render_pixels(snapshot,style,time.monotonic())
    if pixels==last_pixels and owned_icon:
        render_retry=0
        pending=not tray(1,snapshot); return
    bi=BI(); bi.size=c.sizeof(BI); bi.width=n; bi.height=-n; bi.planes=1; bi.bits=32; bits=P(); bitmap=create_dib(None,c.byref(bi),0,c.byref(bits),None,0)
    if not bitmap:
        if failure_since is None: failure_since=time.monotonic()
        diagnostic('CreateDIBSection failed'); return
    mask=None
    try:
        c.memmove(bits,bytes(pixels),len(pixels)); maskdata=(c.c_ubyte*128)(); mask=create_bitmap(n,n,1,1,maskdata)
        if not mask:
            if failure_since is None: failure_since=time.monotonic()
            diagnostic('CreateBitmap failed'); return
        ii=II(); ii.icon=True; ii.mask=mask; ii.color=bitmap; new=create_icon(c.byref(ii))
        if new:
            render_retry=0
            old=owned_icon; icon=owned_icon=new; last_pixels=pixels; pending=not tray(1,snapshot)
            if old: destroy_icon(old)
        else:
            if failure_since is None: failure_since=time.monotonic()
            diagnostic('CreateIconIndirect failed')
    finally:
        if mask: delete_object(mask)
        delete_object(bitmap)

def tray(action,snapshot):
    global tray_registered,last_tray_attempt,failure_since,warned,submitted,identity,last_failure,recovering,last_health
    n=NID(); n.size=c.sizeof(n); n.hwnd=hwnd; n.id=1; n.guid=stable_guid; n.callback=TRAY; n.icon=icon; n.tip='Mouse and Dock Monitor — ' + (tooltip(snapshot) or 'Battery unavailable')
    key=(icon,n.tip)
    if action==1 and tray_registered and submitted==key and not health_due(): return True
    if action==2:
        submitted=None
        was_registered=tray_registered
        tray_registered=False
        return shell_call(2,n,identity) if was_registered or recovering else True
    if action==0 or not tray_registered:
        if time.monotonic()-last_tray_attempt<1 and action!=0: return False
        last_tray_attempt=time.monotonic()
        modes=(identity,'window' if identity=='guid' else 'guid')
        for mode in modes:
            if recovering and shell_call(1,n,mode):
                tray_registered=True
            else:
                tray_registered=shell_call(0,n,mode)
            if tray_registered:
                if mode!=identity:
                    diagnostic('Tray registration switched to '+mode+' identity')
                    shell_call(2,n,identity)
                identity=mode
                break
    else:
        tray_registered=shell_call(1,n,identity)
    if tray_registered:
        if recovering: diagnostic('Tray registration recovered using '+identity+' identity')
        recovering=False
        submitted=key; failure_since=None; warned=False; last_failure=None; last_health=time.monotonic()
    else:
        recovering=True
        submitted=None
        if failure_since is None: failure_since=time.monotonic()
    return tray_registered

def attach(window):
    global hwnd
    hwnd=window

def restart(snapshot):
    global tray_registered,recovering,submitted
    tray_registered=False
    recovering=True
    submitted=None
    tray(0,snapshot)

def close(snapshot):
    global owned_icon,last_pixels
    tray(2,snapshot)
    if owned_icon:
        destroy_icon(owned_icon)
        owned_icon=None
    last_pixels=None


def show_notice(message):
    """Modify only the balloon fields of the registered notification icon."""
    item = NID()
    item.size = c.sizeof(item)
    item.hwnd, item.id, item.guid = hwnd, 1, stable_guid
    item.flags = 0x10 | (0x20 if identity == 'guid' else 0)  # NIF_INFO, NIF_GUID
    item.infoTitle = 'Mouse and Dock Monitor'
    item.info = message
    item.infoFlags = 1  # NIIF_INFO
    if not notify(1, c.byref(item)):
        log.warning('Windows could not display battery notification')
        return False
    return True
