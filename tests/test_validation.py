import copy
import unittest
import settings as cfg

class ValidationTests(unittest.TestCase):
    def test_disconnected_hex_whitespace(self):
        d=copy.deepcopy(cfg.DEFAULT)
        d['disconnected']['color']='#12  34'
        with self.assertRaises(ValueError): cfg.validate(d)
    def test_mapping_not_color_list(self):
        d=copy.deepcopy(cfg.DEFAULT)
        d['colors']={x:True for x in d['colors']}
        with self.assertRaises(ValueError): cfg.validate(d)
    def test_mapping_not_threshold_list(self):
        d=copy.deepcopy(cfg.DEFAULT)
        d['thresholds']={i:True for i in range(4)}
        with self.assertRaises(ValueError): cfg.validate(d)
    def test_default_valid(self):
        cfg.validate(copy.deepcopy(cfg.DEFAULT))
