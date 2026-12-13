import unittest
from unittest.mock import Mock,patch
import threading
import hardware
from shutdown import Cancellation,CancellableTransport
from controller import Controller
import settings

class CancellationTests(unittest.TestCase):
    def test_checkpoint(self):
        stop=threading.Event(); stop.set()
        with self.assertRaises(InterruptedError): hardware.checkpoint(stop)
    def test_transport_passes_event(self):
        h=Mock(); stop=threading.Event()
        t=CancellableTransport(h,stop)
        t.discover(); t.command('path',7,128,bytes(2))
        h.discover.assert_called_once_with(stop=stop)
        h.command.assert_called_once_with('path',7,128,bytes(2),stop=stop)
    def test_controller_propagates_cancel(self):
        h=Mock(); h.discover.side_effect=InterruptedError()
        with self.assertRaises(InterruptedError):
            Controller(h,Mock(),lambda:'now').step(0,settings.DEFAULT)
        h.command.assert_not_called()
    def test_cancel_between_queries(self):
        h=Mock(); h.discover.return_value={'007b':'mouse','007e':'dock'}
        h.command.side_effect=InterruptedError()
        with self.assertRaises(InterruptedError):
            Controller(h,Mock(),lambda:'now').step(0,settings.DEFAULT)
        self.assertEqual(h.command.call_count,1)
    def test_nonblocking_tick(self):
        t=Mock(); t.native_id=42; t.is_alive.side_effect=[True,True,False]
        opener=Mock(return_value=99); cancel=Mock(return_value=False)
        with patch.object(hardware,'bind',side_effect=[opener,cancel]),patch.object(hardware,'close') as close:
            x=Cancellation(t,Mock(),Mock())
            self.assertFalse(x.tick()); self.assertTrue(x.tick()); x.close()
            cancel.assert_called_once_with(99); close.assert_called_once_with(99)
            t.join.assert_not_called()
    def test_open_failure(self):
        t=Mock(); t.native_id=42; t.is_alive.return_value=True
        cancel=Mock()
        with patch.object(hardware,'bind',side_effect=[Mock(return_value=None),cancel]):
            x=Cancellation(t,Mock(),Mock())
            self.assertFalse(x.tick()); x.close()
            cancel.assert_not_called()
