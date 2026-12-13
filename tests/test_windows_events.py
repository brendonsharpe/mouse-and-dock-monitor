import unittest
from windows_events import Requests,relevant_device
class WindowsEventTests(unittest.TestCase):
    def test_filter(self):
        self.assertTrue(relevant_device('HID#VID_1532&PID_007E&MI_00#abc'))
        self.assertTrue(relevant_device('hid#vid_1532&pid_007b&mi_00#abc'))
        self.assertFalse(relevant_device('hid#vid_1234&pid_007e&mi_00#abc'))
    def test_debounce(self):
        r=Requests()
        self.assertEqual(r.consume(['device'],0),(False,False))
        self.assertEqual(r.consume(['device'],.2),(False,False))
        self.assertEqual(r.consume([], .4),(False,False))
        self.assertEqual(r.consume([], .6),(False,True))
        self.assertEqual(r.consume([],1),(False,False))
    def test_manual(self):
        self.assertEqual(Requests().consume(['refresh'],0),(True,False))
