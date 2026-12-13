# -*- mode: python ; coding: utf-8 -*-
from pathlib import Path
base = Path(SPECPATH).resolve()
src = base.parent / 'src'
notices = Path(DISTPATH) / "NOTICES.txt"
a = Analysis([str(src / 'monitor.pyw')], pathex=[str(src)], binaries=[], datas=[(str(notices), '.')], hiddenimports=[], hookspath=[], hooksconfig={}, runtime_hooks=[], excludes=[], noarchive=False)
import sys
sys.path.insert(0, str(base))
from runtime_policy import external_runtime
a.binaries = [entry for entry in a.binaries if not external_runtime(entry[0])]
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='MouseAndDockMonitor', debug=False, bootloader_ignore_signals=False, strip=False, upx=False, console=False, icon=str(base / 'app.ico'), version=str(base / 'version_info.txt'), uac_admin=False)

from PyInstaller.archive.readers import CArchiveReader
archive = CArchiveReader(str(Path(DISTPATH) / 'MouseAndDockMonitor.exe'))
if any(external_runtime(name) for name in archive.toc):
    raise ValueError('External Windows runtime included in portable app')
if archive.extract('NOTICES.txt') != notices.read_bytes():
    raise ValueError('Embedded notices differ from the portable copy')
print('Native runtime inventory:', sorted(n for n in archive.toc if n.lower().endswith(('.dll', '.pyd'))))
