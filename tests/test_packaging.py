import unittest
import tempfile
import struct
from pathlib import Path
from make_icon import make_icon
class PackagingTests(unittest.TestCase):
    def test_icon_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'app.ico'
            make_icon(p)
            data=p.read_bytes()
            self.assertEqual(struct.unpack_from('<HHH',data),(0,1,4))
            for i,n in enumerate((16,32,48,256)):
                width,height,_,_,planes,bits,size,offset=struct.unpack_from('<BBBBHHII',data,6+i*16)
                self.assertEqual((width,height,planes,bits),(n%256,n%256,1,32))
                self.assertLessEqual(offset+size,len(data))
                self.assertEqual(struct.unpack_from('<Iii',data,offset),(40,n,n*2))

    def test_installer_replaces_same_version_payload(self):
        script=(Path(__file__).resolve().parents[1]/'build'/'installer.iss').read_text(encoding='utf-8')
        files=script.split('[Files]',1)[1].split('[Icons]',1)[0]
        self.assertIn('Flags: ignoreversion',files)
        self.assertIn('if InstalledVersionNewer() then',script)
