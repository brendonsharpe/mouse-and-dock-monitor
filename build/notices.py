"""Assemble the redistribution notices using the Python installation being packaged."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
SUPPLEMENTS = {
    'tcl': 'Tcl', 'tk': 'Tk', 'openssl': 'OpenSSL', 'zlib': 'zlib',
    'pyi': 'PyInstaller', 'inno': 'Inno Setup',
}


def assemble(runtime_license):
    parts = [(ROOT / 'THIRD_PARTY_NOTICES.md').read_text(encoding='utf-8')]
    files = [('Mouse and Dock Monitor', ROOT / 'LICENSE'), ('Python', runtime_license)]
    files.extend((title, ROOT / 'build/licenses' / (key + '.txt'))
                 for key, title in SUPPLEMENTS.items())
    for title, path in files:
        text = path.read_text(encoding='utf-8-sig').strip()
        if not text:
            raise ValueError(f'Empty notice file {path}')
        parts.append(f'## {title}\n\n{text}')
    return '\n\n'.join(parts) + '\n'


if __name__ == '__main__':
    text = assemble(Path(sys.base_prefix) / 'LICENSE.txt')
    (ROOT / 'dist').mkdir(exist_ok=True)
    (ROOT / 'dist/NOTICES.txt').write_text(text, encoding='utf-8')
