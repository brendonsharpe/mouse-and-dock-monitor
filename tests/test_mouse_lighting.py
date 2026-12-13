import copy
import logging
import unittest
import settings as cfg
from controller import Controller

class Transport:
    def __init__(self):
        self.calls=[]
        self.devices={'007b':'mouse','007e':'dock'}
        self.fail=False
    def discover(self): return self.devices.copy()
    def command(self,path,cls,cmd,args):
        self.calls.append((path,cls,cmd,args))
        if path=='mouse' and cls==15 and self.fail: raise OSError('lighting failure')
        r=bytearray(91)
        r[6]=len(args)
        r[9:9+len(args)]=args
        if cls==7: r[10]=224 if cmd==128 else 0
        return r
    def mouse(self): return [(c,a) for p,k,c,a in self.calls if p=='mouse' and k==15]

class MouseTests(unittest.TestCase):
    def setUp(self):
        self.h=Transport()
        self.c=Controller(self.h,logging.getLogger('mouse-test'),lambda:'now')
        self.d=copy.deepcopy(cfg.DEFAULT)
        self.m=self.d['mouse_lighting']
    def step(self,t,**kw): return self.c.step(t,self.d,**kw)
    def test_payloads(self):
        for mode,expected in [('off','010400000000'),('spectrum','010403000000'),('random breathing','010402000000'),('breathing','010402010001ffffff'),('static','010401000001ffffff'),('battery','010401000001010203')]:
            self.m['mode']=mode
            self.assertEqual(cfg.effect(4,self.m,(1,2,3)),bytes.fromhex(expected))
    def test_unmanaged(self):
        self.step(0); self.step(60,forced=True)
        self.assertEqual(self.h.mouse(),[])
    def test_brightness_independent(self):
        self.m['mode']='spectrum'
        self.step(0); self.step(60)
        self.m['brightness']=10; self.step(61)
        self.assertEqual(self.h.mouse(),[(2,bytes.fromhex('010403000000')),(4,bytes.fromhex('010480')),(4,bytes.fromhex('01041a'))])
    def test_failure_isolated(self):
        self.m['mode']='static'; self.h.fail=True
        self.assertIsNotNone(self.step(0).battery)
        self.assertIn('Mouse lighting unavailable',self.c.state.status)
        self.h.fail=False; self.step(2)
        self.assertNotIn('Mouse lighting unavailable',self.c.state.status)
    def test_invalidate(self):
        self.m['mode']='spectrum'; self.step(0); self.step(1,invalidate=True)
        self.assertEqual(len(self.h.mouse()),4)
    def test_off(self):
        self.m['mode']='off'; self.step(0)
        self.assertEqual(self.h.mouse(),[(2,bytes.fromhex('010400000000'))])
    def test_invalid(self):
        self.m['brightness']=True
        with self.assertRaises(ValueError): cfg.validate(self.d)
    def test_battery_unknown(self):
        self.m['mode']='battery'
        self.assertIsNone(cfg.effect(4,self.m,None))
    def test_unmanage_after_managed(self):
        self.m['mode']='static'; self.step(0)
        self.m['mode']='unmanaged'; self.step(1)
        self.assertEqual(len(self.h.mouse()),2)
