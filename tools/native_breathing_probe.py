"""Native breathing diagnostic for Razer Mouse Dock 1532:007E.

Uses existing hardware transport. Protocol references:
https://sources.debian.org/src/openrazer/3.5.1%2Bdfsg-2%2Bdeb12u1/driver/razeraccessory_driver.c/
https://github.com/deets-137/DeetsRGB/blob/main/docs/protocol.md
"""
import time
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import hardware as h
import settings as cfg

def main():
    mutex = h.bind(h.kernel, 'CreateMutexW', h.P, h.P, h.B, h.w.LPCWSTR)(None, False, 'Local\\RazerDockMonitor')
    if not mutex:
        raise h.c.WinError(h.c.get_last_error())
    if h.c.get_last_error() == 183:
        h.close(mutex)
        print('Exit Mouse and Dock Monitor before running this diagnostic.')
        return 1
    dock = None
    changed = False
    restore_rgb = (32, 32, 32)
    try:
        devices = h.discover()
        dock = devices.get('007e')
        if not dock:
            print('Dock 1532:007E not found.')
            return 1
        print('Dock:', dock, flush=True)
        if '007b' in devices:
            try:
                r = h.command(devices['007b'], 7, 0x80, bytes(2))
                if r[6] == 2:
                    restore_rgb = cfg.color(cfg.load(), r[10]*100/255)
            except (OSError, RuntimeError) as exc:
                print('Battery unavailable:', exc)
        changed = True
        r = h.command(dock, 15, 2, bytes((1,0,1,0,0,1,153,153,153)))
        print('Static control response:', r.hex(' '), flush=True)
        time.sleep(3)
        args = bytes((1,0,2,1,0,1,153,153,153))
        print('Sending one native breathing command:', args.hex(' '), flush=True)
        r = h.command(dock, 15, 2, args)
        print('Breathing response:', r.hex(' '), flush=True)
        print('Watch the dock for 20 seconds. No HID commands during this interval.', flush=True)
        time.sleep(20)
        print('Observation period complete.', flush=True)
        return 0
    except (OSError, RuntimeError) as exc:
        print('Diagnostic failed:', exc, flush=True)
        return 1
    except KeyboardInterrupt:
        print('Interrupted.', flush=True)
        return 130
    finally:
        if dock and changed:
            try:
                r = h.command(dock, 15, 2, bytes((1,0,1,0,0,1,*restore_rgb)))
                print('Static lighting restored:', r.hex(' '), flush=True)
            except (OSError, RuntimeError) as exc:
                print('Restore failed; restart monitor:', exc, flush=True)
        h.close(mutex)

if __name__ == '__main__':
    raise SystemExit(main())
