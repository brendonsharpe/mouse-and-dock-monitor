import copy
import logging
import unittest
from unittest.mock import Mock, patch

import settings as cfg
from controller import Controller
from tests.test_mouse_lighting import Transport


class DeviceTests(unittest.TestCase):
    def setUp(self):
        self.h = Transport()
        self.c = Controller(self.h, logging.getLogger('preview'), lambda: 'now')
        self.d = copy.deepcopy(cfg.DEFAULT)
        self.m = self.d['mouse_lighting']
        self.dock = self.d['dock_lighting']
        self.m.update(mode='spectrum')
        self.dock.update(mode='random breathing')

    def writes(self, device):
        return [(cmd, args.hex()) for path, cls, cmd, args in self.h.calls
                if path == device and cls == 15]

    def test_forced_refresh_and_independent_levels(self):
        self.c.step(0, self.d)
        self.dock['brightness'] = 10
        self.c.step(60, self.d, forced=True)
        self.assertEqual(self.writes('dock'), [(2,'010002000000'),(4,'0100ff'),(4,'01001a')])
        self.assertEqual(self.writes('mouse'), [(2,'010403000000'),(4,'010480')])

    def test_off_and_resume(self):
        for mode in ('static','breathing','off','spectrum'):
            self.m['mode'] = self.dock['mode'] = mode
            self.c.step(0, self.d)
        for device in ('dock','mouse'):
            self.assertEqual([c for c,_ in self.writes(device)], [2,4,2,2,2,4])

    def test_brightness_mismatch_retry(self):
        original = self.h.command
        def bad(path, cls, cmd, args):
            result = original(path, cls, cmd, args)
            if path == 'dock' and cmd == 4:
                result[6] = 2
            return result
        with patch.object(self.h, 'command', bad):
            state = self.c.step(0, self.d)
            self.assertIn('Lighting unavailable',state.status)
            self.assertIsNotNone(state.battery)
            self.assertFalse(state.charging)
            self.c.step(1, self.d)
        self.assertEqual(len(self.writes('mouse')), 2)
        self.assertNotIn('unavailable', self.c.step(2,self.d).status)
        self.assertEqual([c for c,_ in self.writes('dock')], [2,4,4])

    def test_failed_effect_keeps_level(self):
        self.c.step(0,self.d)
        self.h.fail = True
        self.m['mode'] = 'static'
        self.c.step(1,self.d)
        self.h.fail = False
        self.c.step(3,self.d)
        self.assertEqual([c for c,_ in self.writes('mouse')], [2,4,2,2])

    def test_path_changes_are_independent(self):
        self.c.step(0,self.d)
        self.h.devices['007e'] = 'new'
        self.c.step(3,self.d)
        self.assertEqual(len(self.writes('new')),2)
        self.assertEqual(len(self.writes('mouse')),2)

    def test_disconnected_off(self):
        self.dock['mode'] = 'battery'
        self.d['disconnected']['effect'] = 'off'
        self.h.devices.pop('007b')
        self.c.step(0,self.d)
        self.assertEqual(self.writes('dock'),[(2,'010001000001000000')])

    def test_battery_and_restore_when_unavailable(self):
        self.m['mode'] = self.dock['mode'] = 'battery'
        self.c.step(0,self.d)
        self.assertEqual(self.writes('mouse')[0][1][-6:],self.writes('dock')[0][1][-6:])
        data = copy.deepcopy(self.d)
        data['mouse_lighting']['mode'] = 'off'
        self.c.step(1,self.d,cfg.Preview('mouse',data))
        original = self.h.command
        def offline(path, cls, cmd, args):
            if cls == 7 and cmd == 128:
                raise OSError('battery unavailable')
            return original(path,cls,cmd,args)
        with patch.object(self.h,'command',offline):
            self.c.step(60,self.d)
            self.c.step(62,self.d)
        self.assertEqual(self.writes('mouse')[-2:],self.writes('mouse')[:2])
        self.assertEqual(len(self.writes('mouse')),5)

    def test_unmanaged_no_restore_guess(self):
        self.m['mode'] = self.dock['mode'] = 'unmanaged'
        self.c.step(0,self.d)
        self.assertEqual(self.writes('dock')+self.writes('mouse'),[])
        data = copy.deepcopy(self.d)
        data['mouse_lighting']['mode'] = 'static'
        self.c.step(1,self.d,cfg.Preview('mouse',data))
        self.c.step(2,self.d)
        self.assertEqual(len(self.writes('mouse')),2)
        self.assertFalse(self.writes('dock'))

    def test_stale_snapshot(self):
        self.c.step(0,self.d,fresh=lambda:False)
        self.assertFalse(self.writes('mouse')+self.writes('dock'))
        self.c.step(1,self.d)
        self.assertEqual(len(self.writes('dock')),2)

    def test_isolated_preview_and_stop(self):
        self.c.step(0,self.d)
        for device,other in [('mouse','dock'),('dock','mouse')]:
            self.h.calls.clear()
            data = copy.deepcopy(self.d)
            data[device+'_lighting'].update(mode='static',brightness=0)
            self.c.step(1,self.d,cfg.Preview(device,data))
            self.c.step(2,self.d)
            self.assertFalse(self.writes(other))
            self.assertEqual([c for c,_ in self.writes(device)],[2,4,2,4])


class DraftTests(unittest.TestCase):
    def setUp(self):
        self.parent = copy.deepcopy(cfg.DEFAULT)
        self.events = []
        self.scheduler = Mock()
        self.confirm = Mock(return_value=True)
        self.session = cfg.LightingDraft('mouse',cfg.DEFAULT,self.parent,self.scheduler,
                                         self.events.append,self.confirm)
        self.light = self.session.data['mouse_lighting']

    def test_decline_after_unmanaged(self):
        self.session.toggle()
        self.confirm.assert_not_called()
        self.light['mode'] = 'off'
        self.confirm.return_value = False
        self.session.update()
        self.assertFalse(self.session.active)
        self.assertIsNone(self.events[-1])
        self.assertEqual(self.events[0].draft['mouse_lighting']['mode'],'unmanaged')

    def test_live_draft_and_done(self):
        self.light['mode'] = 'static'
        self.session.update()
        self.assertFalse(self.events)
        self.session.toggle()
        self.light['brightness'] = 10
        self.session.update()
        self.assertEqual([e.draft['mouse_lighting']['brightness'] for e in self.events],[50,10])
        self.confirm.assert_called_once()
        self.session.finish(True)
        self.assertEqual(self.parent['mouse_lighting']['brightness'],10)
        self.assertEqual(cfg.DEFAULT['mouse_lighting']['brightness'],50)
        self.assertIsNone(self.events[-1])

    def test_cancel_pending(self):
        self.light['mode'] = 'spectrum'
        self.session.toggle()
        self.session.timer.schedule()
        callback = self.scheduler.after.call_args.args[1]
        self.session.finish()
        self.scheduler.after_cancel.assert_called_once()
        callback()
        self.assertEqual(len(self.events),2)
        self.assertIsNone(self.events[-1])
        self.assertEqual(self.parent,cfg.DEFAULT)
