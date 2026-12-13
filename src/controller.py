"""Platform independent polling controller. All hardware operations run on one worker."""
from dataclasses import dataclass
import settings as cfg
from battery import percentage

@dataclass(frozen=True)
class State:
    battery: object = None
    charging: object = None
    rgb: tuple = (128,128,128)
    updated: str = 'Never'
    status: str = 'Starting'

@dataclass
class LightState:
    effect: bytes | None = None
    level: bytes | None = None
    battery_effect: bytes | None = None
    failed: tuple | None = None
    refresh: float = 0
    retry: float = 0


class Controller:
    def __init__(self, transport, logger, clock_text):
        self.h=transport
        self.log=logger
        self.clock_text=clock_text
        self.state=State()
        self.errors={}
        self.lights={}
        self.reset()

    def error(self,key,exc):
        message=str(exc)
        if self.errors.get(key)!=message:
            self.log.warning('%s: %s',key,message)
            self.errors[key]=message

    def reset(self):
        self.devices={}
        self.due=self.charge_due=self.scan_due=0
        self.verify_due=0
        self.invalidate_light('mouse')
        self.invalidate_light('dock')

    def invalidate_light(self, device):
        self.lights[device] = LightState()
        self.errors.pop(device, None)

    def apply_light(self, device, pid, zone, battery, now, current, preview, fresh):
        draft = preview.draft if preview and preview.device == device else current
        light = draft[device + '_lighting']
        mode = light['mode']
        if mode == 'unmanaged' and draft is not current:
            # A temporary no-write preview leaves the saved battery fallback intact.
            return
        if pid not in self.devices or mode == 'unmanaged':
            self.invalidate_light(device)
            return
        cache = self.lights[device]
        battery_rgb = cfg.color(draft, battery)
        target = cfg.effect(zone, light, battery_rgb, draft['disconnected'])
        # Preserve the last saved battery color across a temporary preview.
        if target is None:
            target = cache.battery_effect
            if target is None:
                return
        off = mode == 'off' or (zone == 0 and mode == 'battery' and
                                battery_rgb is None and draft['disconnected']['effect'] == 'off')
        level = None if off else cfg.brightness(zone, light['brightness'])
        if cache.failed == (target, level) and now < cache.retry:
            return
        command = 2
        try:
            if target != cache.effect or (zone == 0 and target[2] == 1 and now >= cache.refresh):
                if not fresh():
                    return
                self.write(self.devices[pid], command, target)
                cache.effect = target
                cache.refresh = now + 30
            if mode == 'battery' and draft is current and battery_rgb is not None:
                cache.battery_effect = target
            if off:
                cache.level = None
            elif level != cache.level:
                if not fresh():
                    return
                command = 4
                self.write(self.devices[pid], command, level)
                cache.level = level
            cache.failed = None
            self.errors.pop(device, None)
        except InterruptedError:
            raise
        except (OSError, RuntimeError) as exc:
            # An unacknowledged write may still have reached the device.
            if command == 2:
                cache.effect = None
            else:
                cache.level = None
            cache.failed = (target, level)
            cache.retry = now + current['reconnect']
            self.error(device, exc)

    def write(self, path, command, payload):
        response = self.h.command(path, 15, command, payload)
        if len(response) != 91 or response[6] != len(payload) or response[9:9+len(payload)] != payload:
            raise RuntimeError(f'Lighting command {command} response mismatch')

    def step(self,now,current,preview=None,forced=False,invalidate=False,fresh=lambda: True):
        battery,charging,updated=self.state.battery,self.state.charging,self.state.updated
        try:
            if invalidate:
                self.invalidate_light('dock')
                self.invalidate_light('mouse')
                self.due=self.charge_due=self.verify_due=0
            if forced or invalidate or now>=self.scan_due:
                devices=self.h.discover()
                self.scan_due=now+current['reconnect']
                if devices!=self.devices:
                    self.log.info('Device transition: %s',sorted(devices))
                    for device, pid in (('mouse','007b'), ('dock','007e')):
                        if devices.get(pid) != self.devices.get(pid):
                            self.invalidate_light(device)
                    self.devices=devices
                    self.due=self.charge_due=self.verify_due=0
                    battery=charging=None
            if '007b' in self.devices:
                if forced or now>=self.charge_due:
                    old=charging
                    try:
                        r=self.h.command(self.devices['007b'],7,0x84,bytes(2))
                        if r[6]!=2 or r[10] not in (0,1): raise RuntimeError('Unexpected charging response')
                        charging=bool(r[10])
                        self.errors.pop('charging',None)
                        self.verify_due=0
                    except InterruptedError: raise
                    except (OSError,RuntimeError) as exc:
                        charging=None
                        self.error('charging',exc)
                        if battery is not None and now>=self.verify_due:
                            self.due=0
                            self.verify_due=now+min(current['poll'],10)
                    self.charge_due=now+current['charging_poll']
                    if charging!=old: self.due=0
                if forced or now>=self.due:
                    try:
                        r=self.h.command(self.devices['007b'],7,0x80,bytes(2))
                        if r[6]!=2: raise RuntimeError('Unexpected battery response length')
                        battery=r[10]*100/255
                        updated=self.clock_text()
                        self.due=now+current['poll']
                        self.errors.pop('battery',None)
                    except InterruptedError: raise
                    except (OSError,RuntimeError) as exc:
                        battery=None
                        self.due=now+current['reconnect']
                        self.error('battery',exc)
            else:
                battery=charging=None
            rgb=cfg.color(current,battery) if battery is not None else (128,128,128)
            self.apply_light('dock', '007e', 0, battery, now, current, preview, fresh)
            self.apply_light('mouse', '007b', 4, battery, now, current, preview, fresh)
            status=(f'Battery {percentage(battery)}%' if battery is not None else 'Battery unavailable')+' | '+('Charging' if charging is True else 'Not charging' if charging is False else 'Charging unknown')+' | Dock '+('connected' if '007e' in self.devices else 'absent')
            if 'dock' in self.errors: status+=' | Lighting unavailable'
            if 'mouse' in self.errors: status+=' | Mouse lighting unavailable'
            self.errors.pop('transport',None)
            self.state=State(battery,charging,rgb,updated,status)
        except InterruptedError: raise
        except (OSError,RuntimeError) as exc:
            self.error('transport',exc)
            self.reset()
            self.state=State(updated=updated,status='Waiting to reconnect: '+str(exc))
        return self.state
