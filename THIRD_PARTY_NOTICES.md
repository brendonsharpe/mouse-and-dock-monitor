# Mouse and Dock Monitor notices

Copyright (c) 2026 Brendon Sharpe. The MIT license applies to original project work. Third-party components retain their own terms. Mouse and Dock Monitor is an independent utility. Razer has not endorsed it. Product and company names belong to their respective owners.

## Protocol references

The project credits the OpenRazer contributors for device protocol research, including the mouse, accessory and Chroma command drivers (GPL-2.0-or-later). The diagnostic probe also cites the DeetsRGB protocol notes. These references describe the device interface. Neither upstream project is included as a driver or library.

- https://github.com/openrazer/openrazer/tree/d2ef6275b0a4b8accc30df10993dd0c2ed7f26dd/driver
- https://github.com/deets-137/DeetsRGB/blob/50e625ff47e1131ae1526f08850141a37fc5707d/docs/protocol.md

## Windows distribution

Keep NOTICES.txt with the portable executable. The installer places a copy beside the installed executable. The Windows build combines this document with the project license, the build interpreter's LICENSE.txt and the supplemental license texts under build/licenses.

- Python 3.12 and its standard library come from the Python Software Foundation and contributors.
- Tcl and Tk provide the settings interface. Additional runtime notices include OpenSSL and zlib.
- Windows supplies the Universal CRT. Install the Microsoft Visual C++ x64 Redistributable separately under Microsoft’s terms.
- PyInstaller provides the bootloader and runtime support under its distribution terms, including the bootloader exception.
- The installer is built using Inno Setup by Jordan Russell and Martijn Laan (https://jrsoftware.org/).
