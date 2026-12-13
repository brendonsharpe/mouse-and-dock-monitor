import unittest
from unittest.mock import Mock,patch
import lifecycle

class LifecycleTests(unittest.TestCase):
    def test_acknowledged(self):
        obj=lifecycle.Instance.__new__(lifecycle.Instance)
        obj.find=Mock(return_value=1)
        def send(*args):
            args[-1]._obj.value=1
            return 1
        obj.send=send
        self.assertTrue(obj.activate())
    def test_unacknowledged(self):
        obj=lifecycle.Instance.__new__(lifecycle.Instance)
        obj.find=Mock(return_value=1); obj.send=Mock(return_value=1)
        with patch.object(lifecycle.time,'sleep'):
            self.assertFalse(obj.activate())
    def test_missing_window(self):
        obj=lifecycle.Instance.__new__(lifecycle.Instance)
        obj.find=Mock(return_value=0); obj.send=Mock()
        with patch.object(lifecycle.time,'sleep'):
            self.assertFalse(obj.activate())
        obj.send.assert_not_called()
