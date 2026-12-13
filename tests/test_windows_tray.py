import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
import settings
from unittest.mock import patch
from controller import State
import windows_tray as tray

class ShellTests(unittest.TestCase):
    def setUp(self):
        directory=TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.diagnostic_root=Path(directory.name)/'monitor-data'
        self.real_root=settings.ROOT
        root_patch=patch.object(settings,'ROOT',self.diagnostic_root)
        root_patch.start()
        self.addCleanup(root_patch.stop)

    def test_diagnostics_use_isolated_directory(self):
        tray.diagnostic('Isolated diagnostic test')
        self.assertNotEqual(settings.ROOT,self.real_root)
        self.assertIn('Isolated diagnostic test',(self.diagnostic_root/'tray-errors.log').read_text(encoding='utf-8'))

    def test_registration_and_cache(self):
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=None,warned=False,identity='guid',last_failure=None,recovering=False), patch.object(tray,'notify',return_value=1) as notify:
            self.assertTrue(tray.tray(0,State(battery=50)))
            self.assertTrue(tray.tray(1,State(battery=50)))
            self.assertEqual(notify.call_count,1)
            self.assertTrue(tray.tray(1,State(battery=51)))
            self.assertEqual(notify.call_count,2)
    def test_failure(self):
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=None,warned=False,identity='guid',last_failure=None,recovering=False), patch.object(tray,'notify',return_value=0), patch.object(tray,'diagnostic'):
            self.assertFalse(tray.tray(0,State()))
            self.assertIsNotNone(tray.failure_since)

    def test_path_specific_guids(self):
        self.assertNotEqual(tray.tray_guid(True,r'C:\portable\RazerDockMonitor.exe'),tray.tray_guid(True,r'C:\installed\RazerDockMonitor.exe'))
        self.assertEqual(tray.tray_guid(True,r'C:\installed\RazerDockMonitor.exe'),tray.tray_guid(True,r'C:\installed\RazerDockMonitor.exe'))

    def test_distinct_guids(self):
        self.assertNotEqual(tray.tray_guid(True),tray.tray_guid(False))
        self.assertEqual(tray.tray_guid(True),tray.tray_guid(True))

    def test_fallback_modify_delete(self):
        calls=[]
        def notify(action,ptr):
            calls.append((action,ptr._obj.flags))
            return len(calls)!=1
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=None,warned=False,identity='guid',last_failure=None,recovering=False), patch.object(tray,'notify',side_effect=notify), patch.object(tray,'diagnostic'):
            self.assertTrue(tray.tray(0,State(battery=50)))
            self.assertEqual(tray.identity,'window')
            self.assertTrue(tray.tray(1,State(battery=51)))
            self.assertTrue(tray.tray(2,State()))
            self.assertEqual(calls,[(0,39),(0,7),(2,39),(1,7),(2,7)])

    def test_fallback_survives_explorer_restart(self):
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=None,warned=False,identity='window',last_failure=None,recovering=False), patch.object(tray,'notify',return_value=1) as notify:
            tray.restart(State())
            self.assertTrue(tray.tray_registered)
            self.assertEqual(notify.call_args.args[1]._obj.flags,7)
            self.assertIn('Tray registration recovered',(self.diagnostic_root/'tray-errors.log').read_text(encoding='utf-8'))

    def test_both_modes_fail(self):
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=None,warned=False,identity='guid',last_failure=None,recovering=False), patch.object(tray,'notify',return_value=0) as notify, patch.object(tray,'diagnostic'):
            self.assertFalse(tray.tray(0,State()))
            self.assertEqual(notify.call_count,2)
            self.assertEqual(tray.identity,'guid')

    def test_recovery_modifies_existing_icon(self):
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=1,warned=True,identity='window',last_failure=None,recovering=True), patch.object(tray,'notify',return_value=1) as notify, patch.object(tray,'diagnostic'):
            self.assertTrue(tray.tray(0,State()))
            self.assertEqual(notify.call_args.args[0],1)
            self.assertFalse(tray.recovering)
            self.assertIsNone(tray.failure_since)

    def test_recovery_tries_both_identities(self):
        calls=[]
        def notify(action,ptr):
            calls.append((action,ptr._obj.flags))
            return len(calls)==4
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=1,warned=True,identity='window',last_failure=None,recovering=True), patch.object(tray,'notify',side_effect=notify), patch.object(tray,'diagnostic'):
            self.assertTrue(tray.tray(0,State()))
            self.assertEqual(calls,[(1,7),(0,7),(1,39),(0,39),(2,7)])
            self.assertEqual(tray.identity,'guid')

    def test_repeated_failure_then_recovery(self):
        with patch.multiple(tray,tray_registered=False,last_tray_attempt=0,submitted=None,failure_since=None,warned=False,identity='guid',last_failure=None,recovering=False), patch.object(tray,'notify',return_value=0) as notify, patch.object(tray,'diagnostic'):
            self.assertFalse(tray.tray(0,State()))
            since=tray.failure_since
            self.assertFalse(tray.tray(0,State()))
            self.assertEqual(tray.failure_since,since)
            notify.return_value=1
            self.assertTrue(tray.tray(0,State()))
            self.assertIsNone(tray.failure_since)


class NoticeTests(unittest.TestCase):
    def test_notice_preserves_existing_icon(self):
        for mode,flags in [('guid',0x30),('window',0x10)]:
            with patch.object(tray,'identity',mode), patch.object(tray,'notify',return_value=1) as notify:
                tray.show_notice('Low battery')
                action,ptr = notify.call_args.args
                self.assertEqual(action,1)
                self.assertEqual(ptr._obj.flags,flags)
                self.assertEqual(ptr._obj.info,'Low battery')
