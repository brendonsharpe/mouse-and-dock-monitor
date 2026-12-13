import unittest
from runtime_policy import external_runtime


class RuntimePolicyTests(unittest.TestCase):
    def test_external_runtime(self):
        for name in ('VCRUNTIME140.dll', 'lib/VCRUNTIME140_1.dll',
                     r'lib\ucrtbase.dll', 'api-ms-win-core-file-l1-2-0.dll',
                     'api-ms-win-crt-time-l1-1-0.dll'):
            self.assertTrue(external_runtime(name), name)

    def test_application_dependencies(self):
        for name in ('python312.dll', 'tcl86t.dll', 'tk86t.dll', 'zlib1.dll',
                     '_ctypes.pyd', 'NOTICES.txt'):
            self.assertFalse(external_runtime(name), name)
