"""Windows 10+ supplies UCRT. Microsoft supplies the x64 VC runtime separately."""
from pathlib import PureWindowsPath


def external_runtime(name):
    leaf = PureWindowsPath(name).name.lower()
    return leaf.endswith('.dll') and (
        leaf == 'ucrtbase.dll' or
        leaf.startswith(('api-ms-win-', 'vcruntime', 'msvcp140', 'concrt140'))
    )
