import tempfile
import unittest
from pathlib import Path
from notices import assemble


class NoticeTests(unittest.TestCase):
    def test_runtime_and_supplements(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / 'LICENSE.txt'
            with self.assertRaises(FileNotFoundError):
                assemble(source)
            source.write_text('Runtime marker', encoding='utf-8')
            text = assemble(source)
            for expected in ['Runtime marker', 'MIT License', 'Bootloader Exception',
                             '## Tcl', '## Tk', '## OpenSSL', '## zlib', '## Inno Setup']:
                self.assertIn(expected, text)
