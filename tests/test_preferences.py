import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import settings
from controller import State
from tray_pixels import BatteryAlerts, render_pixels


class PreferenceTests(unittest.TestCase):
    def test_legacy_defaults_and_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'settings.json'
            with patch.object(settings,'PATH',path), patch.object(settings,'ROOT',path.parent):
                path.write_text(json.dumps(dict(schema_version=6, icon='mouse',
                                                dock_lighting=dict(brightness=37))))
                config = settings.load()
                self.assertEqual(config['theme'],'system')
                self.assertFalse(config['low_alert'] or config['full_alert'])
                self.assertEqual(config['icon'],'mouse')
                self.assertEqual(config['dock_lighting']['brightness'],37)
                config.update(theme='dark',icon='percentage',low_alert=True,full_alert=True,low_threshold=15)
                settings.save(config)
                self.assertEqual(settings.load(),config)

    def test_invalid_preferences(self):
        for key, value in [('theme','green'),('icon','number'),('low_alert',1),('full_alert',0),
                           ('low_threshold',True),('low_threshold',100),('low_threshold',0)]:
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                settings.validate(dict(settings.DEFAULT,**{key:value}))

    def test_percent_glyphs_distinct(self):
        frames = {render_pixels(State(n,False),'percentage',0) for n in range(101)}
        self.assertEqual(len(frames),101)
        self.assertTrue(all(len(f)==4096 for f in frames))
        self.assertNotIn(render_pixels(State(),'percentage',0),frames)

    def test_percentage_charging(self):
        charging = State(61,True)
        self.assertNotEqual(render_pixels(charging,'percentage',0),render_pixels(charging,'percentage',1))
        full = State(100,True)
        self.assertEqual(render_pixels(full,'percentage',0),render_pixels(full,'percentage',1))
        self.assertNotEqual(render_pixels(full,'percentage',0),render_pixels(State(100,False),'percentage',0))


class AlertTests(unittest.TestCase):
    def setUp(self):
        self.config = dict(settings.DEFAULT,low_alert=True,full_alert=True)
        self.alerts = BatteryAlerts()

    def check(self,pct,charging=False):
        return self.alerts.check(State(pct,charging),self.config)

    def test_opt_in(self):
        self.config = copy.deepcopy(settings.DEFAULT)
        self.assertIsNone(self.check(1))
        self.assertIsNone(self.check(100,True))

    def test_low_once_until_recharged(self):
        self.assertIsNone(self.check(15,True))
        self.assertIsNone(self.check(15,None))
        self.assertIn('low',self.check(20))
        for pct in (19,None,21,20,22,17,24):
            self.assertIsNone(self.check(pct))
        self.assertIn('low',self.check(19))

    def test_full_only_while_docked(self):
        self.assertIsNone(self.check(100))
        self.assertIsNone(self.check(99.8,True))
        self.assertIn('fully',self.check(100,True))
        self.assertIsNone(self.check(None,None))
        self.assertIsNone(self.check(100,True))
        self.assertIsNone(self.check(100,False))
        self.assertIn('fully',self.check(100,True))

    def test_display_threshold_and_lighting_agree(self):
        from tray_pixels import tooltip
        self.config.update(low_threshold=57,thresholds=[80,57,25,10])
        self.assertEqual(tooltip(State(57.6)), 'Remaining Battery: 58%')
        self.assertIsNone(self.check(57.6))
        self.assertEqual(settings.color(self.config,57.6), settings.color(self.config,58))
        self.assertIn('(57%)',self.check(57.3))
        self.assertEqual(settings.color(self.config,57.3), settings.color(self.config,57))

    def test_percentages_across_hardware_range(self):
        from battery import percentage
        for raw in range(256):
            pct = percentage(raw*100/255)
            self.assertIs(type(pct),int)
            self.assertEqual(pct==100,raw==255)
        self.assertIsNone(percentage(None))
