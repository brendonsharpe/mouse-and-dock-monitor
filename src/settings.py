import json, os, copy
from battery import percentage
from dataclasses import dataclass

@dataclass(frozen=True)
class Preview:
    device: str
    draft: dict

from pathlib import Path
DEFAULT={'poll':60,'reconnect':2,'logging':False,'thresholds':[80,50,25,10],'colors':['#00ff00','#80ff00','#ffff00','#ff5000','#ff0000']}
DEFAULT.update(charging_poll=1,icon='battery',disconnected={'effect':'breathe','color':'#ffffff'})
DEFAULT.update(theme='system',low_alert=False,full_alert=False,low_threshold=20)
MODES = {'unmanaged':'Unmanaged', 'battery':'Battery level', 'static':'Static',
         'breathing':'Breathing', 'random breathing':'Random breathing',
         'spectrum':'Spectrum cycling', 'off':'Off'}
DEFAULT['dock_lighting'] = dict(mode='battery', color='#ffffff', brightness=100)
DEFAULT['mouse_lighting'] = dict(mode='unmanaged', color='#ffffff', brightness=50)
ROOT=Path(os.environ.get('LOCALAPPDATA',str(Path.home())))/'RazerDockMonitor'
PATH=ROOT/'settings.json'
def valid_rgb(value):
    return isinstance(value,str) and len(value)==7 and value[0]=='#' and all(c in '0123456789abcdefABCDEF' for c in value[1:])
def validate(d):
    if type(d['poll']) is not int or not 5<=d['poll']<=3600: raise ValueError('Polling must be 5 to 3600 seconds')
    if type(d['reconnect']) is not int or not 1<=d['reconnect']<=30: raise ValueError('Reconnect must be 1 to 30 seconds')
    t=d['thresholds']; colors=d['colors']
    if not isinstance(t,list) or len(t)!=4 or any(type(x) is not int for x in t) or not 100>t[0]>t[1]>t[2]>t[3]>0: raise ValueError('Thresholds must descend strictly between 0 and 100')
    if not isinstance(colors,list) or len(colors)!=5 or any(not valid_rgb(x) for x in colors): raise ValueError('Invalid RGB color')
    if type(d['logging']) is not bool: raise ValueError('Invalid logging option')
    if type(d['charging_poll']) is not int or not 1<=d['charging_poll']<=60: raise ValueError('Charging polling must be 1 to 60 seconds')
    if d['theme'] not in ('system','light','dark'): raise ValueError('Invalid theme')
    if any(type(d[k]) is not bool for k in ('low_alert','full_alert')): raise ValueError('Invalid alert preference')
    if type(d['low_threshold']) is not int or not 1 <= d['low_threshold'] <= 99:
        raise ValueError('Low battery threshold must be 1 to 99 percent')
    if d['icon'] not in ('mouse','battery','percentage'): raise ValueError('Invalid icon')
    for key in ('dock_lighting', 'mouse_lighting'):
        light = d.get(key)
        if not isinstance(light, dict) or light.get('mode') not in tuple(MODES) or not valid_rgb(light.get('color')):
            raise ValueError(f'Invalid {key} mode or color')
        if type(light.get('brightness')) is not int or not 0 <= light['brightness'] <= 100:
            raise ValueError('Brightness must be 0 to 100')
    x=d['disconnected']
    if not isinstance(x,dict) or x.get('effect') not in ('breathe','off') or not valid_rgb(x.get('color')): raise ValueError('Invalid disconnected lighting')
    return d
def load():
    try:
        saved=json.loads(PATH.read_text())
        if not isinstance(saved,dict): return copy.deepcopy(DEFAULT)
        if type(saved.get('schema_version',0)) is not int: saved['schema_version']=0
        if 'disconnected' in saved and not isinstance(saved['disconnected'],dict): saved.pop('disconnected')
        if saved.get('schema_version',0)<2:
            if saved.get('charging_poll')==3: saved['charging_poll']=1
            if saved.get('icon')=='mouse': saved['icon']='battery'
        if saved.get('schema_version',0)<3 and 'disconnected' in saved:
            x=saved['disconnected']
            if x.get('effect') in ('pulse','flash','solid'): x['effect']='breathe'
            x.pop('duration',None)
        if saved.get('schema_version',0)<4 and isinstance(saved.get('colors'),list) and len(saved['colors'])==6:
            saved['colors']=saved['colors'][:5]
        if saved.get('schema_version',0)<5 and 'brightness' not in saved:
            old=saved.get('disconnected',{}).get('brightness',DEFAULT['dock_lighting']['brightness'])
            saved['brightness']=old if type(old) is int and 5<=old<=100 else DEFAULT['dock_lighting']['brightness']
        if saved.get('schema_version',0) < 6:
            if not isinstance(saved.get('dock_lighting'), dict):
                saved['dock_lighting'] = {}
            saved['dock_lighting'].setdefault('brightness', saved.get('brightness'))
            mouse = saved.get('mouse_lighting')
            if isinstance(mouse, dict) and mouse.get('mode') == 'dual breathing':
                mouse['mode'] = 'breathing'
        result=copy.deepcopy(DEFAULT)
        for key in DEFAULT:
            if key not in saved: continue
            candidate=copy.deepcopy(result)
            if isinstance(DEFAULT[key],dict):
                if not isinstance(saved[key],dict): continue
                for field in DEFAULT[key]:
                    if field not in saved[key]: continue
                    trial=copy.deepcopy(candidate); trial[key][field]=saved[key][field]
                    try: candidate=validate(trial)
                    except (ValueError,KeyError,TypeError,AttributeError): pass
            else: candidate[key]=saved[key]
            try: result=validate(candidate)
            except (ValueError,KeyError,TypeError,AttributeError): pass
        return result
    except (OSError,ValueError,KeyError,TypeError,AttributeError): return copy.deepcopy(DEFAULT)
def save(d):
    validate(d)
    canonical = {k: ({field: d[k][field] for field in default}
                     if isinstance(default, dict) else d[k])
                 for k, default in DEFAULT.items()}
    ROOT.mkdir(parents=True, exist_ok=True)
    tmp = PATH.with_suffix('.tmp')
    tmp.write_text(json.dumps({**canonical, 'schema_version': 6}, indent=2))
    tmp.replace(PATH)


def rgb(s): return tuple(bytes.fromhex(s[1:]))


def effect(zone, light, battery_rgb, disconnected=None):
    mode = light['mode']
    if mode == 'unmanaged':
        return None
    if mode == 'battery' and battery_rgb is None:
        if zone == 4:
            return None
        mode = 'off' if disconnected['effect'] == 'off' else 'breathing'
        light = disconnected
    if mode == 'off':
        return bytes.fromhex('010400000000' if zone else '010001000001000000')
    if mode in ('spectrum', 'random breathing'):
        return bytes((1, zone, 3 if mode == 'spectrum' else 2, 0, 0, 0))
    if mode == 'breathing':
        return bytes((1, zone, 2, 1, 0, 1, *rgb(light['color'])))
    values = battery_rgb if mode == 'battery' else rgb(light['color'])
    return bytes((1, zone, 1, 0, 0, 1, *values))


def brightness(zone, percent):
    return bytes((1, zone, round(percent * 255 / 100)))


def color(d,pct):
    pct = percentage(pct)
    if pct is None: return None
    i=next((i for i,t in enumerate(d['thresholds']) if pct>t),4)
    return rgb(d['colors'][i])


class PreviewThrottle:
    """Sample the latest slider value without waiting for motion to stop."""
    def __init__(self, scheduler, callback):
        self.scheduler = scheduler
        self.callback = callback
        self.pending = None

    def cancel(self):
        if self.pending is not None:
            self.scheduler.after_cancel(self.pending)
            self.pending = None

    def schedule(self):
        if self.pending is None:
            self.pending = self.scheduler.after(100, self.flush)

    def flush(self):
        if self.pending is not None:
            self.cancel()
            self.callback()


class LightingDraft:
    """Device preview session. Navigation keeps edits in the window draft."""
    def __init__(self, device, saved, parent, scheduler, publish, confirm):
        self.device = device
        self.key = device + '_lighting'
        self.saved, self.parent = saved, parent
        self.data = copy.deepcopy(parent)
        self.publish, self.confirm = publish, confirm
        self.timer = PreviewThrottle(scheduler, self.update)
        self.active = self.acknowledged = self.closed = False

    def update(self):
        self.timer.cancel()
        if self.closed or not self.active:
            return
        if (self.saved[self.key]['mode'] == 'unmanaged' and
                self.data[self.key]['mode'] != 'unmanaged' and not self.acknowledged):
            if not self.confirm():
                self.stop()
                return
            self.acknowledged = True
        self.publish(Preview(self.device, copy.deepcopy(self.data)))

    def toggle(self):
        if self.active:
            self.stop()
        elif not self.closed:
            self.active = True
            self.update()

    def stop(self):
        self.timer.cancel()
        if self.active:
            self.publish(None)
        self.active = self.acknowledged = False

    def finish(self, keep=False):
        if self.closed:
            return
        self.closed = True
        self.stop()
        if keep:
            self.parent[self.key] = self.data[self.key].copy()
            if self.device == 'dock':
                self.parent['disconnected'] = self.data['disconnected'].copy()


def confirm_preview(parent, device):
    from tkinter import messagebox
    return messagebox.askokcancel('Unmanaged lighting',
        f'The saved {device} mode is Unmanaged. Its original effect cannot be read. '
        'Stopping or cancelling will leave the last preview lighting on the device. Continue?',
        icon='warning', parent=parent)


def dialog(*args, **kwargs):
    # Keep UI widgets and styles out of the background monitor's startup path.
    from preferences import open_window
    return open_window(*args, **kwargs)
