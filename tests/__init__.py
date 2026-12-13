"""Expose source and build modules for root unittest discovery."""
import sys
from pathlib import Path
root=Path(__file__).resolve().parents[1]
for folder in ('src','build'):
    sys.path.insert(0,str(root/folder))
