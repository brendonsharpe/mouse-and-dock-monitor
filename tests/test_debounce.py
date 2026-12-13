import unittest
from unittest.mock import Mock
from settings import PreviewThrottle

class PreviewThrottleTests(unittest.TestCase):
    def test_rapid_brightness_changes(self):
        scheduler=Mock()
        scheduler.after.side_effect=[1,2,3]
        callback=Mock()
        d=PreviewThrottle(scheduler,callback)
        d.schedule(); d.schedule(); d.schedule()
        scheduler.after.assert_called_once_with(100, d.flush)
        scheduler.after_cancel.assert_not_called()
        callback.assert_not_called()
        scheduler.after.call_args.args[1]()
        callback.assert_called_once_with()
        self.assertIsNone(d.pending)
