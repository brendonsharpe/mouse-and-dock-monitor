"""Cooperative shutdown with repeated Windows synchronous I/O cancellation."""
import ctypes as c
from ctypes import wintypes as w
import hardware as h

def stop_worker(thread, stop, logger):
    stop.set()
    if not thread.is_alive(): return
    open_thread=h.bind(h.kernel,'OpenThread',c.c_void_p,w.DWORD,w.BOOL,w.DWORD)
    cancel=h.bind(h.kernel,'CancelSynchronousIo',w.BOOL,c.c_void_p)
    handle=open_thread(0x0001,False,thread.native_id)
    try:
        if not handle: logger.warning('Unable to open HID worker for cancellation')
        while thread.is_alive():
            if handle:
                if not cancel(handle):
                    error=c.get_last_error()
                    if error!=1168: logger.debug('CancelSynchronousIo: %s',error)
            thread.join(.1)
    finally:
        if handle: h.close(handle)

class CancellableTransport:
    def __init__(self, transport, stop):
        self.transport=transport
        self.stop=stop
    def discover(self):
        return self.transport.discover(stop=self.stop)
    def command(self,*args):
        return self.transport.command(*args,stop=self.stop)

class Cancellation:
    """One cancellation attempt per UI tick; never blocks on a join."""
    def __init__(self,thread,stop,logger):
        self.thread=thread
        self.logger=logger
        stop.set()
        self.handle=None
        self.cancel=None
        if thread.is_alive():
            opener=h.bind(h.kernel,'OpenThread',c.c_void_p,w.DWORD,w.BOOL,w.DWORD)
            self.cancel=h.bind(h.kernel,'CancelSynchronousIo',w.BOOL,c.c_void_p)
            self.handle=opener(1,False,thread.native_id)
            if not self.handle: logger.warning('Unable to open worker for cancellation')
    def tick(self):
        if not self.thread.is_alive(): return True
        if self.handle: self.cancel(self.handle)
        return False
    def close(self):
        if self.handle:
            h.close(self.handle)
            self.handle=None
