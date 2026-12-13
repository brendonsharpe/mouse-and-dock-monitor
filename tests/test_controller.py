import unittest
import logging
import copy
from controller import Controller
import settings as cfg

class Fake:
    def __init__(self):
        self.devices={'007b':'mouse','007e':'dock'}
        self.fail=False
        self.bad_echo=False
        self.calls=[]
    def discover(self): return self.devices.copy()
    def command(self,path,cls,cmd,args):
        self.calls.append((path,cls,cmd,args))
        if path=='mouse' and self.fail: raise OSError('mouse unavailable')
        r=bytearray(91)
        if path=='dock':
            r[6]=len(args)
            if not self.bad_echo: r[9:9+len(args)]=args
        else:
            r[6]=2
            r[10]=0 if cmd==0x84 else 224
        return r
    def lights(self): return [x[3] for x in self.calls if x[0]=='dock' and x[2]==2]
    def levels(self): return [x[3][-1] for x in self.calls if x[0]=='dock' and x[2]==4]

class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.h=Fake()
        self.c=Controller(self.h,logging.getLogger('test'),lambda:'12:00')
        self.cfg=copy.deepcopy(cfg.DEFAULT)
    def preview(self,level,color=None):
        data=copy.deepcopy(self.cfg)
        data['dock_lighting']['brightness']=level
        if color:
            data['dock_lighting'].update(mode='static',color='#'+bytes(color).hex())
        return cfg.Preview('dock',data)
    def step(self,t,preview=None,forced=False): return self.c.step(t,self.cfg,preview,forced)
    def test_refresh_and_static_reassert(self):
        self.step(0); self.step(1)
        self.assertEqual(len(self.h.lights()),1)
        self.step(2,forced=True); self.step(32)
        self.assertEqual(len(self.h.lights()),2)
    def test_breathing_not_restarted(self):
        self.h.devices.pop('007b')
        self.step(0); self.step(40)
        self.assertEqual(len(self.h.lights()),1)
        self.assertEqual(self.h.lights()[0][2],2)
    def test_mouse_failure_and_recovery(self):
        self.step(0); self.h.fail=True
        self.assertIsNone(self.step(1).battery)
        self.assertEqual(self.h.lights()[-1][2],2)
        self.h.fail=False
        self.assertIsNotNone(self.step(2).battery)
        self.assertEqual(self.h.lights()[-1][2],1)
    def test_reconnect_same_path(self):
        self.step(0); self.h.devices={}; self.step(2)
        self.h.devices={'007b':'mouse','007e':'dock'}; self.step(4)
        self.assertEqual(len(self.h.lights()),2)
    def test_preview_restore(self):
        self.step(0); self.step(1,self.preview(100,(1,2,3))); self.step(2)
        self.assertEqual(self.h.lights()[-2][-3:],bytes((1,2,3)))
        self.assertEqual(self.h.lights()[-1][-3:],bytes((0,255,0)))
    def test_bad_echo_not_cached(self):
        self.h.bad_echo=True
        self.assertIn('Lighting unavailable',self.step(0).status)
        self.assertIsNotNone(self.c.state.battery)
        self.assertIsNone(self.c.lights['dock'].effect)
        self.h.bad_echo=False
        self.assertIsNotNone(self.step(2).battery)
    def test_charging_failure_backoff(self):
        self.step(0)
        original=self.h.command
        def command(path,cls,cmd,args):
            if cmd==0x84: raise OSError('charging unavailable')
            return original(path,cls,cmd,args)
        self.h.command=command
        for t in range(1,10): self.step(t)
        self.assertEqual(sum(x[2]==0x80 for x in self.h.calls),2)
    def test_invalidation_reasserts_breathing(self):
        self.h.devices.pop('007b')
        self.step(0)
        self.c.step(1,self.cfg,invalidate=True)
        self.assertEqual(len(self.h.lights()),2)
    def test_same_path_invalidation_refreshes_both_queries(self):
        self.step(0)
        self.h.calls.clear()
        self.c.step(.5,self.cfg,invalidate=True)
        self.assertEqual([x[2] for x in self.h.calls if x[0]=='mouse'],[0x84,0x80])
        self.assertEqual(len(self.h.lights()),1)
    def test_snapshot_immutable(self):
        old=self.step(0); self.h.fail=True; self.step(1)
        self.assertIsNotNone(old.battery)

    def test_global_brightness_keeps_tray_color(self):
        self.cfg['dock_lighting']['brightness']=25
        state=self.step(0)
        self.assertEqual(state.rgb,(0,255,0))
        self.assertEqual(self.h.lights()[-1][-3:],bytes((0,255,0)))
    def test_brightness_preview_restore(self):
        self.step(0); self.step(1,self.preview(20)); self.step(2)
        self.assertEqual(self.h.levels(),[255,51,255])
        self.assertEqual(self.h.lights()[-1][-3:],bytes((0,255,0)))
    def test_brightness_disconnected_reconnect(self):
        self.cfg['dock_lighting']['brightness']=40
        self.h.devices.pop('007b'); self.step(0)
        self.assertEqual(self.h.lights()[-1][-3:],bytes((255,255,255)))
        self.h.devices['007b']='mouse'; self.step(2)
        self.assertEqual(self.h.lights()[-1][-3:],bytes((0,255,0)))

    def test_color_preview_global(self):
        self.cfg['dock_lighting']['brightness']=50
        self.step(0,self.preview(50,(255,128,0)))
        self.assertEqual(self.h.lights()[-1][-3:],bytes((255,128,0)))
    def test_cancel_preview(self):
        self.cfg['dock_lighting']['brightness']=35
        self.step(0,self.preview(80,(255,0,0))); self.step(1)
        self.assertEqual(self.h.lights()[-1][-3:],bytes((0,255,0)))
    def test_exit_preview_restore_step(self):
        self.step(0,self.preview(0)); self.step(1,None)
        self.assertEqual(self.h.levels(),[0,255])
        self.assertEqual(self.h.lights()[-1][-3:],bytes((0,255,0)))
    def test_save_preview(self):
        self.step(0,self.preview(25))
        self.cfg['dock_lighting']['brightness']=25; self.step(1)
        self.assertEqual(self.h.levels(),[64])
        self.assertEqual(len(self.h.lights()),1)
    def test_dock_removal_brightness(self):
        self.cfg['dock_lighting']['brightness']=25; self.step(0)
        self.h.devices.pop('007e'); self.step(2)
        self.h.devices['007e']='dock'; self.step(4)
        self.assertEqual(self.h.lights()[-1][-3:],bytes((0,255,0)))
    def test_identical_brightness(self):
        self.step(0,self.preview(40)); self.step(1,self.preview(40))
        self.assertEqual(len(self.h.lights()),1)
    def test_zero_tray_color(self):
        self.cfg['dock_lighting']['brightness']=0
        self.assertEqual(self.step(0).rgb,(0,255,0))
        self.assertEqual(self.h.levels(),[0])

if __name__=='__main__': unittest.main()
