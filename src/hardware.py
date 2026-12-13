"""Viper Ultimate dock battery monitor. Windows, Python 3.9+. Ctrl+C to stop."""
import ctypes as c
from ctypes import wintypes as w
import struct

hid = c.WinDLL('hid', use_last_error=True)
setup = c.WinDLL('setupapi', use_last_error=True)
kernel = c.WinDLL('kernel32', use_last_error=True)
class GUID(c.Structure):
    _fields_ = [('Data1', w.DWORD), ('Data2', w.WORD), ('Data3', w.WORD), ('Data4', c.c_ubyte * 8)]
class Interface(c.Structure):
    _fields_ = [('cbSize', w.DWORD), ('guid', GUID), ('flags', w.DWORD), ('reserved', c.c_size_t)]
class Caps(c.Structure):
    _fields_ = [('Usage', w.USHORT), ('UsagePage', w.USHORT), ('InputReportByteLength', w.USHORT), ('OutputReportByteLength', w.USHORT), ('FeatureReportByteLength', w.USHORT), ('Reserved', w.USHORT * 17), ('Counts', w.USHORT * 10)]
def bind(dll, name, result, *args):
    f = getattr(dll, name); f.restype = result; f.argtypes = args; return f
P = c.c_void_p
D = w.DWORD
B = w.BOOL
getguid = bind(hid,'HidD_GetHidGuid',None,c.POINTER(GUID))
getset = bind(setup,'SetupDiGetClassDevsW',P,c.POINTER(GUID),w.LPCWSTR,P,D)
enum = bind(setup,'SetupDiEnumDeviceInterfaces',B,P,P,c.POINTER(GUID),D,c.POINTER(Interface))
detail = bind(setup,'SetupDiGetDeviceInterfaceDetailW',B,P,c.POINTER(Interface),P,D,c.POINTER(D),P)
destroy = bind(setup,'SetupDiDestroyDeviceInfoList',B,P)
openfile = bind(kernel,'CreateFileW',P,w.LPCWSTR,D,D,P,D,D,P)
close = bind(kernel,'CloseHandle',B,P)
prep = bind(hid,'HidD_GetPreparsedData',c.c_ubyte,P,c.POINTER(P))
free = bind(hid,'HidD_FreePreparsedData',c.c_ubyte,P)
caps = bind(hid,'HidP_GetCaps',c.c_long,P,c.POINTER(Caps))
invalid = P(-1).value

import time
from functools import reduce
from operator import xor
getfeature = bind(hid,'HidD_GetFeature',c.c_ubyte,P,P,w.ULONG)
setfeature = bind(hid,'HidD_SetFeature',c.c_ubyte,P,P,w.ULONG)

def checkpoint(stop):
    if stop is not None and stop.is_set(): raise InterruptedError('Monitoring stopped')

def discover(stop=None):
    checkpoint(stop)
    found = {}
    g = GUID(); getguid(c.byref(g))
    s = getset(c.byref(g),None,None,0x12)
    if s == invalid: raise c.WinError(c.get_last_error())
    try:
        i = 0
        while True:
            checkpoint(stop)
            it = Interface(); it.cbSize = c.sizeof(it)
            if not enum(s,None,c.byref(g),i,c.byref(it)):
                err = c.get_last_error()
                if err == 259: break
                raise c.WinError(err)
            i += 1
            n = D(); detail(s,c.byref(it),None,0,c.byref(n),None)
            if not n.value: continue
            buf = c.create_string_buffer(n.value)
            struct.pack_into('I',buf,0,8 if c.sizeof(P)==8 else 6)
            if not detail(s,c.byref(it),buf,n,None,None): continue
            path = c.wstring_at(c.addressof(buf)+4)
            for pid in ('007b','007e'):
                if f'vid_1532&pid_{pid}&mi_00#' in path.lower():
                    if pid in found: raise RuntimeError('Multiple matching devices; refusing ambiguous selection')
                    found[pid] = path
    finally: destroy(s)
    return found

def command(path, cls, cmd, args, stop=None):
    checkpoint(stop)
    handle = openfile(path,0,3,None,3,0,None)
    if handle == invalid: raise c.WinError(c.get_last_error())
    try:
        checkpoint(stop)
        data = P()
        if not prep(handle,c.byref(data)): raise RuntimeError('Cannot read HID capabilities')
        try:
            x = Caps()
            if caps(data,c.byref(x)) != 0x110000 or x.FeatureReportByteLength != 91:
                raise RuntimeError('Unexpected feature report size')
        finally: free(data)
        req = bytearray(91); req[2] = 0x3f
        req[6:9] = bytes((len(args),cls,cmd)); req[9:9+len(args)] = args
        req[89] = reduce(xor,req[3:89],0)
        buf = (c.c_ubyte*91).from_buffer_copy(req)
        checkpoint(stop)
        if not setfeature(handle,buf,91): raise c.WinError(c.get_last_error())
        for _ in range(5):
            if stop is None: time.sleep(.1)
            else: stop.wait(.1)
            checkpoint(stop)
            response = (c.c_ubyte*91)()
            if not getfeature(handle,response,91): raise c.WinError(c.get_last_error())
            r = bytes(response)
            if r[:3] == bytes((0,2,0x3f)) and r[7:9] == bytes((cls,cmd)) and r[89] == reduce(xor,r[3:89],0):
                if cls==15 and cmd in (2,4) and (r[6]!=len(args) or r[9:9+len(args)]!=args): continue
                return r
        raise RuntimeError('No matching validated response')
    finally: close(handle)

def color(pct):
    if pct > 80: return 'green',(0,255,0)
    if pct > 50: return 'lime',(128,255,0)
    if pct > 25: return 'yellow',(255,255,0)
    if pct > 10: return 'orange',(255,80,0)
    return 'red',(255,0,0)

def main():
    from battery import percentage
    print('Razer battery monitor. Ctrl+C to stop.',flush=True)
    while True:
        try:
            devices = discover()
            if not all(p in devices for p in ('007b','007e')):
                print('Waiting for mouse and dock...',flush=True)
                time.sleep(3); continue
            try:
                r = command(devices['007b'],7,0x80,bytes(2))
                if r[6] != 2: raise RuntimeError('Unexpected battery response length')
                pct = percentage(r[10]*100/255)
                name,rgb = color(pct)
                message = f'Battery {pct}% | {name}'
            except (OSError,RuntimeError) as exc:
                rgb = (32,32,32); message = f'Battery unknown ({exc}) | dim white'
            command(devices['007e'],15,2,bytes((1,0,1,0,0,1,*rgb)))
            print(message,flush=True)
            time.sleep(5)
        except (OSError,RuntimeError) as exc:
            print(f'Waiting to reconnect: {exc}',flush=True)
            time.sleep(3)

if __name__ == '__main__':
    try: main()
    except KeyboardInterrupt: print('Stopped. Dock retains last color.')
