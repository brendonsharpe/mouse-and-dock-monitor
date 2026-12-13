"""Single instance ownership and activation on Windows."""
import ctypes as c
from ctypes import wintypes as w
import time
import hardware as h
TRAY=0x8001
UPDATE=0x8002
SETTINGS=0x8003
ACTIVATE=0x8004

def installation_active():
    open_mutex=h.bind(h.kernel,'OpenMutexW',c.c_void_p,w.DWORD,w.BOOL,w.LPCWSTR)
    handle=open_mutex(0x100000,False,'Local\\RazerDockMonitorInstall')
    if handle:
        h.close(handle)
        return True
    return c.get_last_error()!=2

class Instance:
    def __init__(self):
        u=c.WinDLL('user32',use_last_error=True)
        p=c.c_void_p
        self.find=h.bind(u,'FindWindowW',p,w.LPCWSTR,w.LPCWSTR)
        self.send=h.bind(u,'SendMessageTimeoutW',c.c_ssize_t,p,w.UINT,c.c_size_t,c.c_ssize_t,w.UINT,w.UINT,c.POINTER(c.c_size_t))
        create=h.bind(h.kernel,'CreateMutexW',p,p,w.BOOL,w.LPCWSTR)
        self.handle=create(None,False,'Local\\RazerDockMonitor')
        error=c.get_last_error()
        if not self.handle: raise c.WinError(error)
        self.primary=error!=183

    def activate(self):
        for _ in range(40):
            window=self.find('RazerDockMonitorWindow','RazerDockMonitor')
            result=c.c_size_t()
            if window and self.send(window,ACTIVATE,0,0,2,100,c.byref(result)) and result.value==1: return True
            time.sleep(.1)
        return False

    def close(self):
        if self.handle:
            h.close(self.handle)
            self.handle=None
