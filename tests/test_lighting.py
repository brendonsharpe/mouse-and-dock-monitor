import unittest
import tempfile
import json
from pathlib import Path
from unittest.mock import patch
import settings as cfg

class LightingTests(unittest.TestCase):
    def test_native(self):
        self.assertEqual(cfg.effect(0,cfg.DEFAULT['dock_lighting'],None,cfg.DEFAULT['disconnected']),bytes.fromhex('01 00 02 01 00 01 ff ff ff'))
    def test_off(self):
        self.assertEqual(cfg.effect(0,{'mode':'off'},None),bytes.fromhex('01 00 01 00 00 01 00 00 00'))
    def test_static(self):
        self.assertEqual(cfg.effect(0,{'mode':'battery'},(0,255,0)),bytes.fromhex('01 00 01 00 00 01 00 ff 00'))
    def test_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            with patch.object(cfg,'PATH',path):
                for effect in ('pulse','flash','solid','off'):
                    path.write_text(json.dumps({'schema_version':2,'disconnected':{'effect':effect,'color':'#123456','brightness':45,'duration':7}}))
                    loaded=cfg.load(); result=loaded['disconnected']
                    self.assertEqual(loaded['dock_lighting']['brightness'],45)
                    self.assertEqual(result,{'effect':'off' if effect=='off' else 'breathe','color':'#123456'})

    def test_five_battery_colors(self):
        self.assertEqual(len(cfg.DEFAULT['colors']),5)
        for pct,index in ((100,0),(80,1),(50,2),(25,3),(10,4),(0,4)):
            self.assertEqual(cfg.color(cfg.DEFAULT,pct),cfg.rgb(cfg.DEFAULT['colors'][index]))
        self.assertIsNone(cfg.color(cfg.DEFAULT,None))

    def test_legacy_color_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            colors=['#112233','#223344','#334455','#445566','#556677']
            with patch.object(cfg,'PATH',path):
                path.write_text(json.dumps({'schema_version':3,'colors':colors+['#abcdef'],'poll':120}))
                result=cfg.load()
                self.assertEqual(result['colors'],colors)
                self.assertEqual(result['poll'],120)

    def test_malformed_config_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            with patch.object(cfg,'PATH',path):
                for raw in ('null','[]','"text"'):
                    path.write_text(raw)
                    self.assertEqual(cfg.load(),cfg.DEFAULT)
                path.write_text(json.dumps({'poll':120,'colors':None,'disconnected':{'effect':'off','brightness':0}}))
                result=cfg.load()
                self.assertEqual(result['poll'],120)
                self.assertEqual(result['colors'],cfg.DEFAULT['colors'])
                self.assertEqual(result['disconnected']['effect'],'off')
                self.assertEqual(result['dock_lighting']['brightness'],100)

    def test_native_levels(self):
        for zone in (0,4):
            for percent,value in ((0,0),(10,26),(50,128),(100,255)):
                self.assertEqual(cfg.brightness(zone,percent),bytes((1,zone,value)))

    def test_dock_modes(self):
        for mode,expected in [('static','010001000001abcdef'),('breathing','010002010001abcdef'),
                              ('random breathing','010002000000'),('spectrum','010003000000')]:
            light=dict(mode=mode,color='#abcdef',brightness=0)
            self.assertEqual(cfg.effect(0,light,None),bytes.fromhex(expected))

    def test_brightness_validation(self):
        import copy
        for value in (-1,101,True,'60'):
            d=copy.deepcopy(cfg.DEFAULT); d['dock_lighting']['brightness']=value
            with self.assertRaises(ValueError): cfg.validate(d)
    def test_schema6_roundtrip(self):
        import copy
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with patch.object(cfg,'ROOT',root),patch.object(cfg,'PATH',root/'settings.json'):
                d=copy.deepcopy(cfg.DEFAULT); d['dock_lighting']['brightness']=0
                cfg.save(d)
                self.assertEqual(cfg.load(),d)
                self.assertEqual(json.loads(cfg.PATH.read_text())['schema_version'],6)

    def test_schema4_valid_brightness(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            with patch.object(cfg,'PATH',path):
                path.write_text(json.dumps({'schema_version':4,'disconnected':{'brightness':35}}))
                self.assertEqual(cfg.load()['dock_lighting']['brightness'],35)
    def test_missing_invalid_legacy_brightness(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            with patch.object(cfg,'PATH',path):
                for x in ({},{'brightness':-1},{'brightness':True},{'brightness':'40'}):
                    path.write_text(json.dumps({'schema_version':4,'disconnected':x}))
                    self.assertEqual(cfg.load()['dock_lighting']['brightness'],100)
    def test_canonical_brightness(self):
        import copy
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            with patch.object(cfg,'ROOT',root),patch.object(cfg,'PATH',root/'settings.json'):
                d=copy.deepcopy(cfg.DEFAULT)
                for level in (0,35,100):
                    d['dock_lighting']['brightness']=level; cfg.save(d)
                    raw=json.loads(cfg.PATH.read_text())
                    self.assertNotIn('brightness',raw)
                    self.assertNotIn('brightness',raw['disconnected'])
                    self.assertEqual(cfg.load(),d)

    def test_schema5_migration(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            with patch.object(cfg,'PATH',path),patch.object(cfg,'ROOT',path.parent):
                legacy=dict(schema_version=5,brightness=0,icon='mouse',poll=95,logging=True,
                            disconnected=dict(effect='off',color='#998877',brightness=5))
                path.write_text(json.dumps(legacy))
                result=cfg.load()
                self.assertEqual(result['mouse_lighting'],cfg.DEFAULT['mouse_lighting'])
                legacy['mouse_lighting']=dict(mode='dual breathing',color='#abcdef',color2='#112233',brightness=12)
                path.write_text(json.dumps(legacy))
                result=cfg.load()
                self.assertEqual(result['mouse_lighting'],dict(mode='breathing',color='#abcdef',brightness=12))
                self.assertEqual(result['dock_lighting']['brightness'],0)
                self.assertEqual(result['disconnected'],dict(effect='off',color='#998877'))
                for k in ('icon','poll','logging'):
                    self.assertEqual(result[k],legacy[k])
                cfg.save(result)
                self.assertNotIn('color2',path.read_text())
                self.assertEqual(cfg.load(),result)

    def test_nested_recovery(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'settings.json'
            with patch.object(cfg,'PATH',path):
                for invalid in (None,[],dict(mode=[],color='#gggggg',brightness=False)):
                    path.write_text(json.dumps(dict(schema_version=6,brightness=42,dock_lighting=invalid,
                        mouse_lighting=dict(brightness=0,mode='unknown',color='#123456'))))
                    result=cfg.load()
                    self.assertEqual(result['dock_lighting'],cfg.DEFAULT['dock_lighting'])
                    self.assertEqual(result['mouse_lighting'],dict(mode='unmanaged',brightness=0,color='#123456'))
