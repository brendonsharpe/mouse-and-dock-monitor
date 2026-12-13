import unittest
from unittest.mock import patch
import startup

class StartupTests(unittest.TestCase):
    def setUp(self):
        p=patch.object(startup,'approval_entry',return_value=None)
        self.approval=p.start()
        self.addCleanup(p.stop)
        owner=patch.object(startup,'registration_owned',return_value=True)
        self.owner=owner.start()
        self.addCleanup(owner.stop)

    def test_existing_registration_preserved(self):
        with patch.object(startup,'startup_entry',return_value=('other.exe',1)), patch.object(startup,'write_startup') as write:
            startup.repair_startup()
            startup.save_transaction({},True,lambda d:None)
            write.assert_not_called()
    def test_enable(self):
        with patch.object(startup,'startup_entry',return_value=None), patch.object(startup,'desired_entry',return_value=('app.exe',1)), patch.object(startup,'write_startup') as write:
            startup.save_transaction({},True,lambda d:None)
            write.assert_called_once_with(('app.exe',1))
    def test_rollback(self):
        with patch.object(startup,'startup_entry',side_effect=[('app.exe',1),None]), patch.object(startup,'write_startup') as write:
            def fail(d): raise OSError('save failed')
            with self.assertRaises(OSError): startup.save_transaction({},False,fail)
            self.assertEqual([x.args[0] for x in write.call_args_list],[None,('app.exe',1)])
    def test_rollback_failure(self):
        with patch.object(startup,'startup_entry',side_effect=[('app.exe',1),None]), patch.object(startup,'write_startup',side_effect=[None,OSError('rollback')]):
            def fail(d): raise OSError('save')
            with self.assertRaisesRegex(OSError,'rollback failed'): startup.save_transaction({},False,fail)

    def test_disabled_approval(self):
        self.approval.return_value=(bytes([3])+bytes(11),startup.winreg.REG_BINARY)
        with patch.object(startup,'startup_entry',return_value=('app.exe',1)):
            self.assertFalse(startup.startup_enabled())

    def test_enabled_approval(self):
        for state in (2,6):
            self.approval.return_value=(bytes([state])+bytes(11),startup.winreg.REG_BINARY)
            with patch.object(startup,'startup_entry',return_value=('app.exe',1)):
                self.assertTrue(startup.startup_enabled())

    def test_unknown_approval(self):
        for value in (b'',b'\x04',b'\xff'):
            self.assertFalse(startup.approval_enabled((value,startup.winreg.REG_BINARY)))

    def test_reenable_preserves_command(self):
        self.approval.return_value=(b'\x03',startup.winreg.REG_BINARY)
        with patch.object(startup,'startup_entry',return_value=('other.exe',1)), patch.object(startup,'write_startup') as run, patch.object(startup,'write_approval') as approval:
            startup.set_startup(True)
            run.assert_not_called()
            approval.assert_called_once_with(None)

    def test_approval_rollback(self):
        old=(b'\x03',startup.winreg.REG_BINARY)
        self.approval.side_effect=[old,None]
        with patch.object(startup,'startup_entry',return_value=('app.exe',1)), patch.object(startup,'write_approval') as approval:
            with self.assertRaises(OSError):
                startup.save_transaction({},True,lambda _: (_ for _ in ()).throw(OSError('save')))
            self.assertEqual([x.args[0] for x in approval.call_args_list],[None,old])

    def test_unchanged_settings_do_not_read_registry(self):
        with patch.object(startup,'startup_entry') as read, patch.object(startup,'write_startup') as write:
            saved=[]
            startup.save_transaction({'poll':60},None,saved.append)
            self.assertEqual(saved,[{'poll':60}])
            read.assert_not_called()
            write.assert_not_called()

    def test_external_registration_change_preserved(self):
        with patch.object(startup,'startup_entry',side_effect=[('app.exe',1),('external.exe',1)]), patch.object(startup,'write_startup') as write:
            with self.assertRaisesRegex(OSError,'changed externally'):
                startup.save_transaction({},False,lambda _: (_ for _ in ()).throw(OSError('save')))
            write.assert_called_once_with(None)

    def test_failed_write_not_rolled_back(self):
        with patch.object(startup,'startup_entry',return_value=('app.exe',1)), patch.object(startup,'write_startup',side_effect=OSError('denied')) as write:
            with self.assertRaisesRegex(OSError,'denied'):
                startup.save_transaction({},False,lambda _:None)
            write.assert_called_once_with(None)

    def test_invalid_approval_type(self):
        self.assertFalse(startup.approval_enabled(('2',startup.winreg.REG_SZ)))

    def test_unrelated_registration_preserved(self):
        self.owner.return_value=False
        with patch.object(startup,'startup_entry',return_value=('unrelated.exe',1)), patch.object(startup,'write_startup') as write:
            with self.assertRaisesRegex(OSError,'Unrelated startup'):
                startup.set_startup(True)
            write.assert_not_called()

class BrandMigrationTests(unittest.TestCase):
    def test_recognizes_only_expected_portable_names(self):
        for filename in ('MouseAndDockMonitor.exe', 'RazerDockMonitor.exe', 'other.exe'):
            command = f'"C:\\Apps\\{filename}" --startup'
            self.assertEqual(startup.registration_owned((command, startup.winreg.REG_SZ)),
                             filename != 'other.exe')
