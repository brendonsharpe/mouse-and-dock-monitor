"""Windows CI comparison in fresh processes, without real devices or registry writes."""
import ctypes as c
import gc
from pathlib import Path
import runpy
import sys
import time
import tkinter as tk


def working_set():
    # PROCESS_MEMORY_COUNTERS on x64 begins with two DWORDs and two SIZE_Ts.
    counters = (c.c_size_t * 9)()
    if not c.windll.psapi.GetProcessMemoryInfo(c.c_void_p(-1), c.byref(counters), c.sizeof(counters)):
        raise c.WinError()
    return counters[2] / 2**20


def measure(source):
    sys.path.insert(0, str(source))
    app = runpy.run_path(str(source / 'monitor.pyw'))['main']
    env = app.__globals__
    env['repair_startup'] = lambda: None
    env['startup_enabled'] = lambda: False
    env['h'].discover = lambda stop=None: {}
    env['cfg'].load = lambda: env['cfg'].DEFAULT
    env['tray_ui'].notify = lambda *_: True
    original = tk.Tk
    results = {}

    def sample():
        root = env['ui_root']
        cpu, start = time.process_time(), time.perf_counter()

        def finish():
            results['cpu'] = 100*(time.process_time()-cpu)/(time.perf_counter()-start)
            results['idle'] = working_set()
            for attempt in range(3):
                begin = time.perf_counter()
                env['open_settings']()
                window = env['settings_root']
                window.update_idletasks()
                results[f'open{attempt}'] = (time.perf_counter()-begin)*1000
                window.tk.call(window.protocol('WM_DELETE_WINDOW'))
            gc.collect()
            results['closed'] = working_set()
            env['closing'] = True
        root.after(10000, finish)

    def create():
        root = original()
        root.after(750, sample)
        root.after(20000, root.quit)
        return root

    tk.Tk = create
    app()
    if 'closed' not in results:
        raise RuntimeError('Benchmark did not complete')
    print(f'{source}: idle CPU % (one core), working set MiB, open times ms, closed MiB',
          {k:round(v,3) for k,v in results.items()})


if __name__ == '__main__':
    measure(Path(sys.argv[1]).resolve())
