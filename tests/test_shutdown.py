import unittest
from unittest.mock import Mock,patch
import shutdown

class ShutdownTests(unittest.TestCase):
    def test_finished_worker(self):
        t=Mock(); t.is_alive.return_value=False
        stop=Mock()
        with patch.object(shutdown.h,'bind') as bind:
            shutdown.stop_worker(t,stop,Mock())
            bind.assert_not_called()
        stop.set.assert_called_once()
    def test_cancel_and_join(self):
        t=Mock(); t.native_id=123; t.is_alive.side_effect=[True,True,False]
        opener=Mock(return_value=99); cancel=Mock(return_value=True)
        with patch.object(shutdown.h,'bind',side_effect=[opener,cancel]),patch.object(shutdown.h,'close') as close:
            shutdown.stop_worker(t,Mock(),Mock())
            opener.assert_called_once_with(1,False,123)
            cancel.assert_called_once_with(99)
            t.join.assert_called_once_with(.1)
            close.assert_called_once_with(99)
